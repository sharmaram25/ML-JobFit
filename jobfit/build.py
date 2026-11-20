"""Offline index builder.

    python -m jobfit build --data job_skills.csv

Pipeline
--------
1. Stream the CSV in chunks; parse titles (incl. LinkedIn URLs) and split skill lists.
2. Canonicalise every skill string (normalize.skill_key), mine acronym aliases ("(ABA)").
3. Canonicalise titles, then map the long tail of rare titles onto frequent roles by
   longest-n-gram head matching ("registered nurse icu nights" -> "registered nurse icu").
4. Build the posting x skill matrix, role skill-prevalence profiles (overall and per
   seniority level), education / experience requirements, top employers.
5. Hold out 5% of postings, rebuild the profiles on the remaining 95%, and evaluate the
   exact ranking function the app uses (several blend weights; the best is kept).
6. Skill co-occurrence (lift) for related skills and learning "bridges".
7. Persist one compressed index file + a human-readable model card JSON.
"""

from __future__ import annotations

import csv
import io
import json
import math
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
from scipy import sparse

from . import __version__
from . import normalize as N
from . import taxonomy as T

INDEX_FILE = "jobfit_index.joblib"
CARD_FILE = "model_card.json"
INDEX_VERSION = 2

TITLE_COLS = ["job_title", "title", "position", "role", "designation", "job_name"]
LINK_COLS = ["job_link", "url", "link", "job_url", "posting_url"]
SKILL_COLS = ["job_skills", "skills", "skill_list", "skills_list", "required_skills", "keywords", "tags", "competencies"]
COMPANY_COLS = ["company", "company_name", "employer", "organization"]


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _norm_col(c: str) -> str:
    return "".join(ch for ch in c.lower() if ch.isalnum())


def detect_columns(path: Path) -> tuple[str, dict[str, Optional[str]]]:
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        head = f.read(65536)
    try:
        sep = csv.Sniffer().sniff(head.split("\n", 1)[0], delimiters=",;\t|").delimiter
    except csv.Error:
        sep = ","
    cols = list(pd.read_csv(io.StringIO(head), sep=sep, nrows=2, dtype=str).columns)
    normed = {_norm_col(c): c for c in cols}

    def pick(cands: list[str]) -> Optional[str]:
        for c in cands:
            if _norm_col(c) in normed:
                return normed[_norm_col(c)]
        return None

    mapping = {"title": pick(TITLE_COLS), "link": pick(LINK_COLS), "skills": pick(SKILL_COLS),
               "company": pick(COMPANY_COLS)}
    if mapping["skills"] is None:
        mapping["skills"] = next((c for c in cols if "skill" in c.lower()), None)
    if mapping["title"] is None and mapping["link"] is None:
        mapping["title"] = next((c for c in cols if "title" in c.lower()), None)
    if mapping["skills"] is None or (mapping["title"] is None and mapping["link"] is None):
        raise SystemExit(f"Could not find title/link and skills columns in {cols}. "
                         f"Use --title-col / --skills-col to specify them.")
    return sep, mapping


# ======================================================================================
# Pass 1: read + canonicalise
# ======================================================================================
class Corpus:
    def __init__(self):
        self.key2id: dict[str, int] = {}
        self.keys: list[str] = []
        self.raw2kid: dict[str, int] = {}
        self.raw_counts: Counter = Counter()
        self.paren_aliases: Counter = Counter()
        self.rows: list[np.ndarray] = []
        self.kids: list[np.ndarray] = []
        self.title_text: list[str] = []
        self.title_keys: list[str] = []
        self.levels: list[str] = []
        self.companies: list[str] = []
        self.links: list[str] = []
        self.n = 0

    def kid(self, key: str) -> int:
        i = self.key2id.get(key)
        if i is None:
            i = len(self.keys)
            self.key2id[key] = i
            self.keys.append(key)
        return i


def read_corpus(path: Path, max_rows: Optional[int], overrides: dict) -> Corpus:
    sep, cols = detect_columns(path)
    cols.update({k: v for k, v in overrides.items() if v})
    log(f"Columns: {cols} (sep={sep!r})")
    usecols = [c for c in {cols["title"], cols["link"], cols["skills"], cols["company"]} if c]
    corpus = Corpus()
    skill_key = N.skill_key.__wrapped__  # avoid lru churn; we keep our own dict
    reader = pd.read_csv(path, sep=sep, usecols=usecols, dtype=str, chunksize=200_000,
                         on_bad_lines="skip", encoding_errors="replace")
    for chunk in reader:
        if max_rows and corpus.n >= max_rows:
            break
        if max_rows:
            chunk = chunk.iloc[: max_rows - corpus.n]
        chunk = chunk[chunk[cols["skills"]].notna()]
        n0 = corpus.n
        # ---- titles
        if cols["title"]:
            titles = chunk[cols["title"]].fillna("").astype(str).tolist()
            comps = chunk[cols["company"]].fillna("").astype(str).tolist() if cols["company"] else [""] * len(chunk)
            if not cols["company"] and cols["link"]:
                comps = [N.split_job_link(u)[1] for u in chunk[cols["link"]].fillna("")]
        else:
            parts = [N.split_job_link(u) for u in chunk[cols["link"]].fillna("")]
            titles = [p[0] for p in parts]
            comps = [p[1] for p in parts]
        links = chunk[cols["link"]].fillna("").astype(str).tolist() if cols["link"] else [""] * len(chunk)
        for t in titles:
            k, lvl = N.title_key(t)
            corpus.title_keys.append(k)
            corpus.levels.append(lvl)
        corpus.title_text.extend(titles)
        corpus.companies.extend(N.company_name(c) for c in comps)
        corpus.links.extend(links)
        # ---- skills
        ex = chunk[cols["skills"]].str.split(r"\s*[,;|]\s*").explode().str.strip()
        ex = ex[ex.notna() & (ex != "")]
        local_rows = chunk.index.get_indexer(ex.index)  # chunk labels -> row positions within the chunk
        vc = ex.value_counts()
        corpus.raw_counts.update(vc.to_dict())
        for raw in vc.index:
            if raw not in corpus.raw2kid:
                key = skill_key(raw)
                corpus.raw2kid[raw] = corpus.kid(key) if key else -1
                if "(" in raw:
                    pa = N.paren_alias(raw)
                    if pa:
                        corpus.paren_aliases[pa] += int(vc[raw])
        kid_arr = ex.map(corpus.raw2kid).to_numpy(dtype=np.int64)
        ok = kid_arr >= 0
        pairs = np.unique(np.stack([local_rows[ok] + n0, kid_arr[ok]], axis=1), axis=0)
        corpus.rows.append(pairs[:, 0].astype(np.int32))
        corpus.kids.append(pairs[:, 1].astype(np.int32))
        corpus.n += len(chunk)
        log(f"  read {corpus.n:,} postings | {len(corpus.keys):,} distinct skill keys")
    return corpus


# ======================================================================================
# Roles
# ======================================================================================
def assign_roles(title_keys: list[str], n: int) -> tuple[list[str], np.ndarray]:
    counts = Counter(title_keys)
    freq_min = max(3, int(n * 2e-5))
    frequent = {k: c for k, c in counts.items() if c >= freq_min and len(k) >= 3}
    log(f"  {len(counts):,} distinct cleaned titles; {len(frequent):,} frequent (>= {freq_min})")
    mapped: dict[str, str] = {}
    for k in counts:
        if k in frequent:
            mapped[k] = k
            continue
        best, best_len, best_c = "", 0, 0
        for g in N.title_ngrams(k):
            nw = g.count(" ") + 1
            if nw < best_len:
                break
            if nw < 2 and g != k:
                continue  # single-word partial matches are too vague ("manager")
            c = frequent.get(g)
            if c and (nw > best_len or c > best_c):
                best, best_len, best_c = g, nw, c
        mapped[k] = best
    role_counts = Counter(mapped[k] for k in title_keys)
    role_counts.pop("", None)
    role_min = max(5, int(n * 4e-5))
    roles = sorted([r for r, c in role_counts.items() if c >= role_min], key=lambda r: -role_counts[r])
    rid = {r: i for i, r in enumerate(roles)}
    assign = np.array([rid.get(mapped[k], -1) for k in title_keys], dtype=np.int32)
    log(f"  {len(roles):,} roles with >= {role_min} postings cover {(assign >= 0).mean():.1%} of postings")
    return roles, assign


# ======================================================================================
# Profiles & scoring (shared by evaluation and the final index)
# ======================================================================================
def one_hot(labels: np.ndarray, n_classes: int) -> sparse.csr_matrix:
    ok = labels >= 0
    rows = np.nonzero(ok)[0]
    return sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, labels[ok])),
                             shape=(len(labels), n_classes))


def role_profiles(X: sparse.csr_matrix, roles: np.ndarray, n_roles: int):
    A = one_hot(roles, n_roles)
    counts = (A.T @ X).tocsr()
    n_r = np.asarray(A.sum(axis=0)).ravel()
    return counts, n_r


def scoring_matrices(counts: sparse.csr_matrix, n_r: np.ndarray, idf: np.ndarray, match_mask: np.ndarray,
                     min_p: float = 0.02, core_p: float = 0.10):
    """Role centroid matrix (L2-normalised) and core-skill weight matrix for coverage."""
    P = sparse.diags(1.0 / np.maximum(n_r, 1)) @ counts
    P = P.tocsr()
    P.data[P.data < min_p] = 0
    P = P @ sparse.diags(match_mask.astype(np.float32))
    P.eliminate_zeros()
    W = (P @ sparse.diags(idf)).tocsr()
    norms = np.sqrt(np.asarray(W.multiply(W).sum(axis=1)).ravel())
    Wn = (sparse.diags(1.0 / np.maximum(norms, 1e-9)) @ W).tocsr().astype(np.float32)
    C = P.copy()
    C.data[C.data < core_p] = 0
    C.eliminate_zeros()
    Wc = (C @ sparse.diags(idf)).tocsr().astype(np.float32)
    denom = np.asarray(Wc.sum(axis=1)).ravel().astype(np.float32)
    return Wn, Wc, denom


def score_batch(U: sparse.csr_matrix, idf: np.ndarray, Wn, Wc, denom, alpha: float):
    Ub = U.copy()
    Ub.data[:] = 1
    Uw = Ub @ sparse.diags(idf)
    un = np.sqrt(np.asarray(Uw.multiply(Uw).sum(axis=1)).ravel())
    Uw = sparse.diags(1.0 / np.maximum(un, 1e-9)) @ Uw
    sim = (Uw @ Wn.T).toarray()
    cov = (Ub @ Wc.T).toarray() / np.maximum(denom, 1e-9)[None, :]
    return alpha * sim + (1 - alpha) * cov


def family_match(a: str, b: str) -> bool:
    wa, wb = set(a.split()), set(b.split())
    return bool(wa) and bool(wb) and (wa <= wb or wb <= wa)


def evaluate(X, roles, role_names, idf, match_mask, eligible_roles, rng, test_frac=0.05, max_test=20000):
    log("Evaluating ranking on held-out postings ...")
    have = np.nonzero((roles >= 0) & eligible_roles[np.maximum(roles, 0)])[0]
    rng.shuffle(have)
    n_test = min(max_test, int(len(have) * test_frac))
    test = np.sort(have[:n_test])
    train_mask = np.ones(X.shape[0], dtype=bool)
    train_mask[test] = False
    tr_roles = roles.copy()
    tr_roles[~train_mask] = -1
    counts, n_r = role_profiles(X, tr_roles, len(role_names))
    Wn, Wc, denom = scoring_matrices(counts, n_r, idf, match_mask)
    Xm = (X @ sparse.diags(match_mask.astype(np.float32))).tocsr()
    Xm.eliminate_zeros()
    Ut = Xm[test]
    yt = roles[test]
    # realistic user input: a handful of skills
    rows, cols = [], []
    for i in range(Ut.shape[0]):
        idx = Ut.indices[Ut.indptr[i]:Ut.indptr[i + 1]]
        if len(idx) > 6:
            idx = rng.choice(idx, 6, replace=False)
        rows.extend([i] * len(idx))
        cols.extend(idx.tolist())
    U6 = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, cols)), shape=Ut.shape)
    penalty = np.where(eligible_roles, 0.0, -1e3)[None, :]
    popular = np.argsort(-np.where(eligible_roles, n_r, -1))[:10]

    def run(U, alpha):
        ranks = np.full(U.shape[0], 999, dtype=np.int32)
        fam5 = np.zeros(U.shape[0], dtype=bool)
        for s in range(0, U.shape[0], 2000):
            S = score_batch(U[s:s + 2000], idf, Wn, Wc, denom, alpha) + penalty
            top = np.argsort(-S, axis=1)[:, :10]
            for j in range(top.shape[0]):
                y = yt[s + j]
                hit = np.nonzero(top[j] == y)[0]
                if len(hit):
                    ranks[s + j] = hit[0]
                fam5[s + j] = any(family_match(role_names[r], role_names[y]) for r in top[j, :5])
        return {"top1": float((ranks < 1).mean()), "top5": float((ranks < 5).mean()),
                "top10": float((ranks < 10).mean()),
                "mrr": float(np.where(ranks < 10, 1.0 / (ranks + 1), 0).mean()),
                "family_top5": float(fam5.mean())}

    results = {}
    for alpha in (0.0, 0.25, 0.5, 0.75, 1.0):
        r_full, r_six = run(Ut, alpha), run(U6, alpha)
        results[str(alpha)] = {"all_skills": r_full, "six_skills": r_six}
        log(f"  alpha={alpha:.2f}  all: top1={r_full['top1']:.3f} top5={r_full['top5']:.3f}  "
            f"six: top1={r_six['top1']:.3f} top5={r_six['top5']:.3f} family@5={r_six['family_top5']:.3f}")
    # k-nearest-neighbour vote over real (training) postings - the alternative "knn" ranking method
    pool = np.nonzero(train_mask & (roles >= 0))[0]
    pool = rng.choice(pool, size=min(60000, len(pool)), replace=False)
    Pw = Xm[pool].copy()
    Pw.data[:] = 1
    Pw = Pw @ sparse.diags(idf)
    pn = np.sqrt(np.asarray(Pw.multiply(Pw).sum(axis=1)).ravel())
    PwT = (sparse.diags(1.0 / np.maximum(pn, 1e-9)) @ Pw).T.tocsc()
    pool_roles = roles[pool]

    def metrics(ranks, fam5):
        return {"top1": float((ranks < 1).mean()), "top5": float((ranks < 5).mean()),
                "top10": float((ranks < 10).mean()),
                "mrr": float(np.where(ranks < 10, 1.0 / (ranks + 1), 0).mean()),
                "family_top5": float(fam5.mean())}

    def run_knn(U, k=150):
        """Evaluates both the pure k-NN vote and the hybrid (similarity x neighbour support)."""
        out = {m: (np.full(U.shape[0], 999, dtype=np.int32), np.zeros(U.shape[0], dtype=bool)) for m in ("knn", "hybrid")}
        Ub = U.copy()
        Ub.data[:] = 1
        Uw = Ub @ sparse.diags(idf)
        un = np.sqrt(np.asarray(Uw.multiply(Uw).sum(axis=1)).ravel())
        Uw = (sparse.diags(1.0 / np.maximum(un, 1e-9)) @ Uw).tocsr()
        kk = min(k, len(pool))
        for s in range(0, U.shape[0], 1000):
            S = (Uw[s:s + 1000] @ PwT).toarray()
            nn = np.argpartition(-S, kk - 1, axis=1)[:, :kk]
            votes = np.zeros((S.shape[0], len(role_names)))
            rows_ = np.repeat(np.arange(S.shape[0]), kk)
            np.add.at(votes, (rows_, pool_roles[nn].ravel()), np.take_along_axis(S, nn, axis=1).ravel())
            sim = (Uw[s:s + 1000] @ Wn.T).toarray()
            vn = votes / np.maximum(votes.max(axis=1, keepdims=True), 1e-9)
            scores = {"knn": votes + penalty, "hybrid": sim * (0.5 + 0.5 * vn) + penalty}
            for m, sc in scores.items():
                ranks, fam5 = out[m]
                top = np.argsort(-sc, axis=1)[:, :10]
                for j in range(top.shape[0]):
                    y = yt[s + j]
                    hit = np.nonzero(top[j] == y)[0]
                    if len(hit):
                        ranks[s + j] = hit[0]
                    fam5[s + j] = any(family_match(role_names[r], role_names[y]) for r in top[j, :5])
        return {m: metrics(*v) for m, v in out.items()}

    full, six = run_knn(Ut), run_knn(U6)
    knn = {"all_skills": full["knn"], "six_skills": six["knn"], "k": 150, "pool": int(len(pool))}
    hybrid = {"all_skills": full["hybrid"], "six_skills": six["hybrid"], "k": 150}
    for name, r in (("knn", knn), ("hybrid", hybrid)):
        log(f"  {name:10s} all: top1={r['all_skills']['top1']:.3f} top5={r['all_skills']['top5']:.3f}  "
            f"six: top1={r['six_skills']['top1']:.3f} top5={r['six_skills']['top5']:.3f} family@5={r['six_skills']['family_top5']:.3f}")
    best = max(results, key=lambda a: results[a]["six_skills"]["top5"] + results[a]["all_skills"]["top5"])
    baseline = {"top1": float(np.isin(yt, popular[:1]).mean()), "top5": float(np.isin(yt, popular[:5]).mean()),
                "top10": float(np.isin(yt, popular[:10]).mean())}
    log(f"  best alpha = {best}; popularity baseline top5={baseline['top5']:.3f}")
    return float(best), {"n_test": int(n_test), "n_train": int(train_mask.sum()), "by_alpha": results,
                         "best_alpha": float(best), "best": results[best], "baseline_popularity": baseline,
                         "knn": knn, "hybrid": hybrid}


# ======================================================================================
# Co-occurrence
# ======================================================================================
def cooccurrence(X: sparse.csr_matrix, df: np.ndarray, cand: np.ndarray, top_k: int = 24, min_co: int = 5):
    """For each candidate skill, the most associated skills by p(j|i) * log2(lift)."""
    n = X.shape[0]
    Xc = X[:, cand].tocsc()
    XcT = Xc.T.tocsr()
    out_idx = np.full((len(cand), top_k), -1, dtype=np.int32)
    out_co = np.zeros((len(cand), top_k), dtype=np.int32)
    out_lift = np.zeros((len(cand), top_k), dtype=np.float32)
    dfc = df[cand].astype(np.float64)
    bs = 600
    for s in range(0, len(cand), bs):
        C = (XcT[s:s + bs] @ Xc).toarray()
        for j in range(C.shape[0]):
            C[j, s + j] = 0
        C[C < min_co] = 0
        pj_i = C / dfc[s:s + bs, None]
        lift = C * n / (dfc[s:s + bs, None] * dfc[None, :])
        score = pj_i * np.log2(np.maximum(lift, 1.0))
        top = np.argsort(-score, axis=1)[:, :top_k]
        for j in range(top.shape[0]):
            t = top[j][score[j, top[j]] > 0]
            out_idx[s + j, :len(t)] = cand[t]
            out_co[s + j, :len(t)] = C[j, t]
            out_lift[s + j, :len(t)] = lift[j, t]
    return out_idx, out_co, out_lift


# ======================================================================================
# Main build
# ======================================================================================
def build(data: Path, out_dir: Path, max_rows: Optional[int] = None, overrides: Optional[dict] = None,
          evidence_n: int = 60000, seed: int = 42) -> dict:
    t0 = time.time()
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"Reading {data} ...")
    corpus = read_corpus(data, max_rows, overrides or {})
    n = corpus.n
    rows = np.concatenate(corpus.rows)
    kids = np.concatenate(corpus.kids)
    n_keys = len(corpus.keys)

    # ---- acronym aliases mined from "Long Name (ABBR)"
    abbr_best: dict[str, tuple[str, int]] = {}
    for (abbr, full), c in corpus.paren_aliases.items():
        if c >= 10 and (abbr not in abbr_best or c > abbr_best[abbr][1]):
            abbr_best[abbr] = (full, c)
    remap = np.arange(n_keys, dtype=np.int32)
    mined_aliases = {}
    df_raw = np.bincount(kids, minlength=n_keys)
    for abbr, (full, c) in abbr_best.items():
        if len(abbr) < 2 or full not in corpus.key2id:
            continue
        fa = corpus.key2id[full]
        if abbr in corpus.key2id:
            ab = corpus.key2id[abbr]
            if remap[ab] != ab or remap[fa] != fa:
                continue
            # the more common spelling becomes canonical ("sql" beats "structured query language")
            if df_raw[ab] >= df_raw[fa]:
                remap[fa] = ab
                mined_aliases[full] = abbr
            else:
                remap[ab] = fa
                mined_aliases[abbr] = full
        else:
            mined_aliases[abbr] = full
    kids = remap[kids]
    pairs = np.unique(np.stack([rows, kids], axis=1), axis=0)
    rows, kids = pairs[:, 0], pairs[:, 1]
    log(f"Mined {len(mined_aliases)} acronym aliases; {len(rows):,} posting-skill pairs")

    # ---- per-key attributes (all keys, before pruning, so long experience phrases count)
    edu_rx, exp_rx = N._EDU_RX, N._EXP_RX
    edu_lvl = np.array([N.education_level(k) if edu_rx.search(k) and N.skill_type(k) == "education" else 0
                        for k in corpus.keys], dtype=np.int8)
    exp_yrs = np.array([(N.experience_years(k) or 0) if ("year" in k or "yr" in k) and exp_rx.search(k) else 0
                        for k in corpus.keys], dtype=np.int8)
    post_edu = np.full(n, 99, dtype=np.int16)
    m = edu_lvl[kids] > 0
    np.minimum.at(post_edu, rows[m], edu_lvl[kids[m]])
    post_edu[post_edu == 99] = 0
    post_exp = np.zeros(n, dtype=np.int16)
    m = exp_yrs[kids] > 0
    np.maximum.at(post_exp, rows[m], exp_yrs[kids[m]])

    # ---- vocabulary
    df_all = np.bincount(kids, minlength=n_keys)
    min_df = max(2, int(n * 1.5e-5))
    keep = np.nonzero(df_all >= min_df)[0]
    keep = keep[np.argsort(-df_all[keep], kind="stable")]
    keep = np.array([k for k in keep if N.skill_type(corpus.keys[k]) != "experience"], dtype=np.int64)
    new_id = np.full(n_keys, -1, dtype=np.int32)
    new_id[keep] = np.arange(len(keep), dtype=np.int32)
    V = len(keep)
    vk = new_id[kids]
    ok = vk >= 0
    X = sparse.csr_matrix((np.ones(ok.sum(), dtype=np.float32), (rows[ok], vk[ok])), shape=(n, V))
    df = np.asarray((X > 0).sum(axis=0)).ravel().astype(np.int32)
    skill_keys = [corpus.keys[k] for k in keep]
    log(f"Vocabulary: {V:,} skills with >= {min_df} postings (from {n_keys:,} keys)")

    # display names: most frequent raw spelling per key
    best_raw: dict[int, tuple[int, str]] = {}
    for raw, kid in corpus.raw2kid.items():
        if kid < 0:
            continue
        kid = int(remap[kid])
        c = corpus.raw_counts[raw]
        cur = best_raw.get(kid)
        if cur is None or c > cur[0]:
            best_raw[kid] = (c, raw)

    def display(kid: int, key: str) -> str:
        raw = best_raw.get(kid, (0, ""))[1]
        if not raw or raw.lower() == raw or raw.upper() == raw and len(raw) > 5:
            return N.prettify(key)
        if N.skill_key.__wrapped__(raw) != key:  # alias-mapped spelling, e.g. "Excel" for "microsoft excel"
            return N.prettify(key)
        return raw[0].upper() + raw[1:]

    skill_names = [display(int(k), corpus.keys[k]) for k in keep]
    skill_types = [N.skill_type(k) for k in skill_keys]
    skill_cats = [N.skill_category(k, t) for k, t in zip(skill_keys, skill_types)]
    match_mask = np.array([t in T.MATCHING_TYPES for t in skill_types], dtype=bool)
    idf = (np.log((n + 1) / (df + 1)) + 1).astype(np.float32)

    # ---- roles
    log("Assigning roles ...")
    role_keys, roles = assign_roles(corpus.title_keys, n)
    R = len(role_keys)
    role_names = [N.prettify(k) for k in role_keys]
    comp_counter: dict[int, Counter] = defaultdict(Counter)
    for r, c in zip(roles.tolist(), corpus.companies):
        if r >= 0 and c:
            comp_counter[r][c] += 1
    top_companies = [comp_counter[r].most_common(25) for r in range(R)]
    n_role_all = np.bincount(roles[roles >= 0], minlength=R)
    top_share = np.array([N.employer_concentration(tc, int(k)) for tc, k in zip(top_companies, n_role_all)])
    eligible = np.array([k not in T.GENERIC_ROLES for k in role_keys], dtype=bool) & (top_share < T.SINGLE_EMPLOYER_SHARE)
    log(f"  {int((top_share >= T.SINGLE_EMPLOYER_SHARE).sum())} single-employer titles and "
        f"{int(sum(k in T.GENERIC_ROLES for k in role_keys))} broad titles excluded from recommendations")

    # ---- evaluation (train/test split) then final profiles on everything
    best_alpha, eval_report = evaluate(X, roles, role_keys, idf, match_mask, eligible, rng)
    counts, n_r = role_profiles(X, roles, R)
    Wn, Wc, denom = scoring_matrices(counts, n_r, idf, match_mask)
    # calibration: how similar real postings are to their own role profile (global, monotonic)
    Xm = (X @ sparse.diags(match_mask.astype(np.float32))).tocsr()
    Xm.data[:] = 1
    Xw = Xm @ sparse.diags(idf)
    xn = np.sqrt(np.asarray(Xw.multiply(Xw).sum(axis=1)).ravel())
    Xw = (sparse.diags(1.0 / np.maximum(xn, 1e-9)) @ Xw).tocsr()
    sims = np.zeros(n, dtype=np.float32)
    order = np.argsort(roles, kind="stable")
    bounds = np.searchsorted(roles[order], np.arange(R + 1))
    for r in range(R):
        idx = order[bounds[r]:bounds[r + 1]]
        if len(idx):
            sims[idx] = (Xw[idx] @ Wn[r].T).toarray().ravel()
    own = sims[(roles >= 0) & (xn > 0)]
    calib = np.quantile(own, np.linspace(0, 1, 101)).astype(np.float32)
    log(f"Calibration: median posting-to-role similarity {calib[50]:.3f}")
    counts.data[counts.data < 2] = 0
    counts.eliminate_zeros()
    counts = counts.astype(np.int32)

    # ---- per role x level profiles
    level_idx = np.array([T.LEVELS.index(l) for l in corpus.levels], dtype=np.int32)
    L = len(T.LEVELS)
    rl = np.where(roles >= 0, roles * L + level_idx, -1)
    rl_counts, rl_n = role_profiles(X, rl, R * L)
    level_n = rl_n.reshape(R, L).astype(np.int32)
    rl_counts.data[rl_counts.data < 2] = 0
    rl_counts.eliminate_zeros()
    small = np.repeat(rl_n < 30, np.diff(rl_counts.indptr))
    rl_counts.data[small] = 0
    rl_counts.eliminate_zeros()
    rl_counts = rl_counts.astype(np.int32)

    # ---- education / experience per role
    edu_dist = np.zeros((R, 6), dtype=np.int32)
    exp_hist = np.zeros((R, 31), dtype=np.int32)
    has = roles >= 0
    np.add.at(edu_dist, (roles[has], post_edu[has]), 1)
    np.add.at(exp_hist, (roles[has], np.minimum(post_exp[has], 30)), 1)

    # ---- employers overall
    all_companies = Counter(c for c in corpus.companies if c)

    # ---- global level & education distribution
    global_levels = Counter(corpus.levels)
    global_edu = np.bincount(post_edu, minlength=6)

    # ---- co-occurrence (matching-type skills only)
    log("Computing skill co-occurrence ...")
    cand = np.nonzero(match_mask)[0][:15000]
    co_idx, co_cnt, co_lift = cooccurrence(X, df, cand)
    co_row = np.full(V, -1, dtype=np.int32)
    co_row[cand] = np.arange(len(cand), dtype=np.int32)

    # ---- evidence postings (real examples shown to users)
    log("Sampling evidence postings ...")
    pool = np.nonzero(roles >= 0)[0]
    ev = np.sort(rng.choice(pool, size=min(evidence_n, len(pool)), replace=False))
    ev_X = X[ev].tocsr()
    ev_titles = [N.prettify(" ".join(corpus.title_text[i].lower().split())) for i in ev]
    ev_meta = {
        "title": ev_titles,
        "company": [corpus.companies[i] for i in ev],
        "link": [corpus.links[i] for i in ev],
        "level": [corpus.levels[i] for i in ev],
        "role": roles[ev].astype(np.int32),
        "edu": post_edu[ev].astype(np.int8),
        "exp": post_exp[ev].astype(np.int8),
    }

    # ---- lookup aliases: curated + mined (only those resolving into the vocabulary)
    key_to_vid = {k: i for i, k in enumerate(skill_keys)}
    aliases = {}
    for a, full in {**T.SKILL_ALIASES, **mined_aliases}.items():
        if full in key_to_vid and a not in key_to_vid:
            aliases[a] = full

    build_secs = time.time() - t0
    card = {
        "app_version": __version__,
        "index_version": INDEX_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "build_seconds": round(build_secs, 1),
        "source_file": data.name,
        "n_postings": int(n),
        "n_postings_with_role": int(has.sum()),
        "n_skill_keys_raw": int(n_keys),
        "n_skills": int(V),
        "min_skill_df": int(min_df),
        "n_roles": int(R),
        "n_roles_recommendable": int(eligible.sum()),
        "role_coverage": float(has.mean()),
        "n_companies": int(len(all_companies)),
        "mined_aliases": len(mined_aliases),
        "evaluation": eval_report,
        "scoring": {"alpha": best_alpha, "min_prevalence": 0.02, "core_prevalence": 0.10,
                    "calibration_median": float(calib[50])},
    }
    index = {
        "version": INDEX_VERSION,
        "card": card,
        "skills": {"keys": skill_keys, "names": skill_names, "types": skill_types, "cats": skill_cats,
                   "df": df, "idf": idf, "match_mask": match_mask},
        "aliases": aliases,
        "scoring": {"Wn": Wn, "Wc": Wc, "denom": denom, "calib": calib},
        "roles": {"keys": role_keys, "names": role_names, "n": n_r.astype(np.int32), "eligible": eligible,
                  "counts": counts, "level_n": level_n, "rl_counts": rl_counts, "edu": edu_dist,
                  "exp": exp_hist, "companies": top_companies},
        "cooc": {"row": co_row, "idx": co_idx, "cnt": co_cnt, "lift": co_lift},
        "evidence": {"X": ev_X, **ev_meta},
        "global": {"levels": dict(global_levels), "edu": global_edu.astype(np.int64),
                   "top_companies": all_companies.most_common(50), "n": int(n)},
    }
    log(f"Saving index to {out_dir / INDEX_FILE} ...")
    joblib.dump(index, out_dir / INDEX_FILE, compress=3)
    (out_dir / CARD_FILE).write_text(json.dumps(card, indent=2), encoding="utf-8")
    size_mb = (out_dir / INDEX_FILE).stat().st_size / 1e6
    log(f"Done in {time.time() - t0:.0f}s - index {size_mb:.1f} MB, {R:,} roles, {V:,} skills")
    return card
