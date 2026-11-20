"""Query engine over the built index.

All scores are explainable:
  * similarity  - cosine between the user's IDF-weighted skill vector and the role's
                  prevalence x IDF profile (the ranking function, validated on held-out postings)
  * match       - similarity calibrated against real postings: "your skill mix is closer to this
                  role than X% of real postings are to their own role" (monotonic -> same order)
  * coverage    - share of the role's core-skill weight (skills in >= 10% of postings) you have
"""

from __future__ import annotations

import difflib
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import quote_plus

import joblib
import numpy as np
from scipy import sparse

from . import normalize as N
from . import taxonomy as T
from .normalize import employer_concentration, is_job_board
from .build import CARD_FILE, INDEX_FILE, INDEX_VERSION
from .extract import (Extractor, detect_education, detect_required_education, detect_required_years,
                      detect_resume_years)

LEVELS = T.LEVELS
EDU_NAMES = T.EDUCATION_NAMES


def confidence(n: int) -> dict:
    if n >= 500:
        return {"level": "high", "label": "High confidence", "n": int(n)}
    if n >= 150:
        return {"level": "medium", "label": "Medium confidence", "n": int(n)}
    return {"level": "low", "label": "Limited data", "n": int(n)}


def level_for_years(years: Optional[float]) -> Optional[str]:
    if years is None:
        return None
    if years < 1:
        return "Entry"
    if years < 4:
        return "Mid"
    if years < 8:
        return "Senior"
    return "Lead"


def learning_links(name: str) -> list[dict]:
    q = quote_plus(name)
    return [
        {"label": "Coursera", "url": f"https://www.coursera.org/search?query={q}"},
        {"label": "YouTube", "url": f"https://www.youtube.com/results?search_query={q}+tutorial"},
        {"label": "freeCodeCamp", "url": f"https://www.freecodecamp.org/news/search/?query={q}"},
        {"label": "edX", "url": f"https://www.edx.org/search?q={q}"},
        {"label": "Google", "url": f"https://www.google.com/search?q=learn+{q}"},
    ]


class IndexMissing(RuntimeError):
    pass


class Engine:
    def __init__(self, index_dir: Path | str):
        index_dir = Path(index_dir)
        path = index_dir / INDEX_FILE
        if not path.exists():
            raise IndexMissing(f"No index found at {path}. Build it with: python -m jobfit build --data job_skills.csv")
        I = joblib.load(path)
        if I.get("version") != INDEX_VERSION:
            raise IndexMissing("The index was built by a different version. Rebuild it with: python -m jobfit build")
        self.card = I["card"]
        self.build_id = self.card["built_at"]
        self.method_scores = self._method_scores(self.card)
        # Default ranking: the hybrid (fit x evidence). Pure k-NN scores highest at guessing a posting's own title
        # because it leans toward high-volume roles, but that can surface roles with weak skill fit; the hybrid
        # keeps fit primary. Falls back to similarity for indexes built before the hybrid existed.
        self.best_method = "hybrid" if "hybrid" in self.method_scores else "similarity"
        S = I["skills"]
        self.s_keys: list[str] = S["keys"]
        self.s_names: list[str] = S["names"]
        self.s_types: list[str] = S["types"]
        self.s_cats: list[str] = S["cats"]
        self.s_df = np.asarray(S["df"], dtype=np.int64)
        self.idf = np.asarray(S["idf"], dtype=np.float32)
        self.match_mask = np.asarray(S["match_mask"], dtype=bool)
        self.V = len(self.s_keys)
        self.key2id = {k: i for i, k in enumerate(self.s_keys)}
        self.aliases: dict[str, str] = I["aliases"]
        self.n_postings = int(self.card["n_postings"])

        R_ = I["roles"]
        self.r_keys: list[str] = R_["keys"]
        self.r_names: list[str] = R_["names"]
        self.r_n = np.asarray(R_["n"], dtype=np.int64)
        self.r_eligible = np.asarray(R_["eligible"], dtype=bool)
        self.R = len(self.r_keys)
        self.counts: sparse.csr_matrix = R_["counts"].tocsr()
        self.counts_csc = self.counts.tocsc()
        self.level_n = np.asarray(R_["level_n"])
        self.rl_counts: sparse.csr_matrix = R_["rl_counts"].tocsr()
        self.r_edu = np.asarray(R_["edu"])
        self.r_exp = np.asarray(R_["exp"])
        self.r_companies = R_["companies"]
        # A "role" posted almost entirely by one employer is usually that employer's own title string
        # ("Guest Advocate Cashier ..." at one retailer); keep it browsable but don't recommend it.
        self.r_concentration = np.array([employer_concentration(c, int(n)) for c, n in zip(self.r_companies, self.r_n)])
        self.r_single_employer = self.r_concentration >= T.SINGLE_EMPLOYER_SHARE
        self.r_eligible = self.r_eligible & ~self.r_single_employer
        self.rkey2id = {k: i for i, k in enumerate(self.r_keys)}

        Sc = I["scoring"]
        self.Wn: sparse.csr_matrix = Sc["Wn"].tocsr()
        self.WnT = self.Wn.T.tocsr()
        self.Wc: sparse.csr_matrix = Sc["Wc"].tocsr()
        self.denom = np.asarray(Sc["denom"], dtype=np.float32)
        self.calib = np.asarray(Sc["calib"], dtype=np.float32)

        C = I["cooc"]
        self.co_row = C["row"]
        self.co_idx = C["idx"]
        self.co_cnt = C["cnt"]
        self.co_lift = C["lift"]

        E = I["evidence"]
        self.ev_X: sparse.csr_matrix = E["X"].tocsr()
        self.ev = {k: E[k] for k in ("title", "company", "link", "level", "role", "edu", "exp")}
        Xw = self.ev_X @ sparse.diags(self.idf * self.match_mask)
        nrm = np.sqrt(np.asarray(Xw.multiply(Xw).sum(axis=1)).ravel())
        self.ev_Xw = (sparse.diags(1.0 / np.maximum(nrm, 1e-9)) @ Xw).tocsr()
        self.ev_by_role: dict[int, np.ndarray] = {}
        roles_arr = np.asarray(self.ev["role"])
        order = np.argsort(roles_arr, kind="stable")
        bounds = np.searchsorted(roles_arr[order], np.arange(self.R + 1))
        for r in range(self.R):
            self.ev_by_role[r] = order[bounds[r]:bounds[r + 1]]

        self.glob = I["global"]
        self.extractor = Extractor(self.s_keys, self.s_types, self.s_df, self.aliases,
                                   min_df=max(10, int(self.n_postings * 4e-5)),
                                   single_min_df=max(25, int(self.n_postings * 2.5e-4)),
                                   role_keys=set(self.r_keys), curated_aliases=set(T.SKILL_ALIASES))
        # suggestion lists (ordered by popularity)
        self._sugg_skills = [(self.s_keys[i], self.s_names[i].lower(), i) for i in range(self.V)
                             if self.s_types[i] in ("hard", "soft", "credential")]
        self._sugg_roles = sorted(range(self.R), key=lambda r: -self.r_n[r])
        self._fuzzy_pool = [self.s_keys[i] for i in range(min(self.V, 40000)) if self.match_mask[i]]
        # role-role similarity (dense, small: R x R float16 is fine up to ~10k roles)
        self._role_sim = None

    @staticmethod
    def _method_scores(card: dict) -> dict:
        ev = card.get("evaluation", {})
        out = {}
        for m, a in (("similarity", "1.0"), ("blend", "0.5"), ("coverage", "0.0")):
            r = ev.get("by_alpha", {}).get(a)
            if r:
                out[m] = r["six_skills"]["top5"] + r["all_skills"]["top5"]
        for m in ("knn", "hybrid"):
            if ev.get(m):
                out[m] = ev[m]["six_skills"]["top5"] + ev[m]["all_skills"]["top5"]
        return out

    # ================================================================== helpers
    def skill_brief(self, sid: int) -> dict:
        return {"id": int(sid), "name": self.s_names[sid], "type": self.s_types[sid], "category": self.s_cats[sid],
                "postings": int(self.s_df[sid]), "share": float(self.s_df[sid] / self.n_postings)}

    def role_brief(self, rid: int) -> dict:
        return {"id": int(rid), "name": self.r_names[rid], "postings": int(self.r_n[rid]),
                "confidence": confidence(int(self.r_n[rid])),
                "generic": bool(not self.r_eligible[rid] and not self.r_single_employer[rid]),
                "single_employer": bool(self.r_single_employer[rid]),
                "employer_concentration": float(self.r_concentration[rid])}

    def calibrate(self, sim: np.ndarray | float) -> np.ndarray | float:
        return np.interp(sim, self.calib, np.linspace(0, 100, len(self.calib)))

    def prevalence_row(self, rid: int) -> tuple[np.ndarray, np.ndarray]:
        row = self.counts[rid]
        return row.indices, row.data / max(1, self.r_n[rid])

    def user_vector(self, sids: Iterable[int]) -> sparse.csr_matrix:
        sids = sorted({int(s) for s in sids if 0 <= int(s) < self.V and self.match_mask[int(s)]})
        if not sids:
            return sparse.csr_matrix((1, self.V), dtype=np.float32)
        w = self.idf[sids]
        w = w / np.linalg.norm(w)
        return sparse.csr_matrix((w, ([0] * len(sids), sids)), shape=(1, self.V), dtype=np.float32)

    # ================================================================== skill lookup
    def resolve(self, text: str) -> tuple[Optional[int], str]:
        raw = str(text or "").strip()
        if not raw:
            return None, "empty"
        if raw.isdigit() and int(raw) < self.V:
            return int(raw), "id"
        key = N.skill_key(raw)
        if key in self.key2id:
            return self.key2id[key], "exact"
        if key in self.aliases and self.aliases[key] in self.key2id:
            return self.key2id[self.aliases[key]], "alias"
        low = raw.lower().strip()
        if low in self.key2id:
            return self.key2id[low], "exact"
        if key.endswith("s") and key[:-1] in self.key2id:
            return self.key2id[key[:-1]], "plural"
        close = difflib.get_close_matches(key, self._fuzzy_pool, n=1, cutoff=0.9)
        if close:
            return self.key2id[close[0]], "fuzzy"
        return None, "unknown"

    def resolve_many(self, items: list[str]) -> dict:
        resolved, unknown, seen = [], [], set()
        for it in items[:300]:
            sid, kind = self.resolve(it)
            if sid is None:
                unknown.append({"input": it, "suggestions": self.suggest_skills(it, 4)})
                continue
            if sid in seen:
                continue
            seen.add(sid)
            resolved.append({**self.skill_brief(sid), "input": it, "match": kind})
        return {"resolved": resolved, "unknown": unknown}

    def suggest_skills(self, q: str, limit: int = 10) -> list[dict]:
        qn = N.skill_key(q) or str(q).lower().strip()
        if not qn:
            return []
        prefix, inner = [], []
        alias_hit = self.aliases.get(qn)
        if alias_hit and alias_hit in self.key2id:
            prefix.append(self.key2id[alias_hit])
        for key, low, i in self._sugg_skills:
            if key.startswith(qn) or low.startswith(qn):
                prefix.append(i)
                if len(prefix) >= limit * 2:
                    break
            elif len(inner) < limit and (" " + qn) in (" " + key):
                inner.append(i)
        out, seen = [], set()
        for i in prefix + inner:
            if i not in seen:
                seen.add(i)
                out.append(self.skill_brief(i))
            if len(out) >= limit:
                break
        return out

    def suggest_roles(self, q: str, limit: int = 10) -> list[dict]:
        qn = " ".join(re.sub(r"[^a-z0-9+#& ]", " ", str(q).lower()).split())
        if not qn:
            return [self.role_brief(r) for r in self._sugg_roles[:limit] if self.r_eligible[r]][:limit]
        words = qn.split()
        prefix, inner = [], []
        for r in self._sugg_roles:
            k = self.r_keys[r]
            if k.startswith(qn):
                prefix.append(r)
            elif all((" " + w) in (" " + k) for w in words):
                inner.append(r)
            if len(prefix) >= limit:
                break
        return [self.role_brief(r) for r in (prefix + inner)[:limit]]

    # ================================================================== recommendations
    def _scores(self, sids: list[int]):
        u = self.user_vector(sids)
        sim = np.asarray((u @ self.WnT).todense()).ravel()
        ub = u.copy()
        ub.data[:] = 1
        cov = np.asarray((ub @ self.Wc.T).todense()).ravel() / np.maximum(self.denom, 1e-9)
        return u, sim, cov

    def _core(self, rid: int, min_p: float = 0.10):
        idx, p = self.prevalence_row(rid)
        m = (p >= min_p) & self.match_mask[idx]
        idx, p = idx[m], p[m]
        w = p * self.idf[idx]
        o = np.argsort(-w)
        return idx[o], p[o], w[o]

    def _fit_requirements(self, rid: int, education: Optional[int], years: Optional[float]) -> dict:
        edu = self.r_edu[rid]
        stated_edu = int(edu[1:].sum())
        out = {"education": None, "experience": None}
        if stated_edu:
            dist = edu[1:] / stated_edu
            typical = int(np.argmax(edu[1:]) + 1)
            res = {"stated_share": float(stated_edu / max(1, self.r_n[rid])), "typical": EDU_NAMES[typical],
                   "typical_level": typical}
            if education is not None and education > 0:
                res["meets_share"] = float(dist[:education].sum())
            out["education"] = res
        exp = self.r_exp[rid]
        stated = int(exp[1:].sum())
        if stated:
            years_axis = np.arange(1, exp.shape[0])
            cdf = np.cumsum(exp[1:]) / stated
            med = int(years_axis[np.searchsorted(cdf, 0.5)])
            res = {"stated_share": float(stated / max(1, self.r_n[rid])), "median_years": med}
            if years is not None:
                res["meets_share"] = float(exp[1:int(min(30, math.floor(years))) + 1].sum() / stated) if years >= 1 else 0.0
            out["experience"] = res
        return out

    def recommend(self, sids: list[int], education: Optional[int] = None, years: Optional[float] = None,
                  limit: int = 12, include_generic: bool = False, min_postings: int = 0,
                  exclude: Optional[list[int]] = None, category: Optional[str] = None,
                  method: Optional[str] = None) -> dict:
        """Rank roles for a skill set.

        method: "hybrid" (default: similarity x support from the 150 most similar real postings), "similarity",
        "knn" (similarity-weighted vote of those postings), "blend" (50/50 similarity + coverage) or "coverage".
        Whatever the ranking, every result reports the same calibrated match and coverage.
        """
        sids = [s for s in dict.fromkeys(int(s) for s in sids) if 0 <= s < self.V]
        usable = [s for s in sids if self.match_mask[s]]
        if not usable:
            return {"results": [], "used_skills": [], "ignored_skills": [self.skill_brief(s) for s in sids]}
        u, sim, cov = self._scores(usable)
        mask = np.ones(self.R, dtype=bool)
        if not include_generic:
            mask &= self.r_eligible
        if min_postings:
            mask &= self.r_n >= min_postings
        if exclude:
            mask[[e for e in exclude if 0 <= e < self.R]] = False
        method = method or self.best_method
        if method == "coverage":
            rank = cov
        elif method == "blend":
            rank = 0.5 * sim + 0.5 * cov
        elif method in ("knn", "hybrid"):
            ev_sims = np.asarray((self.ev_Xw @ u.T).todense()).ravel()
            nn = np.argsort(-ev_sims)[:150]
            votes = np.zeros(self.R)
            np.add.at(votes, np.asarray(self.ev["role"])[nn], ev_sims[nn])
            if method == "knn":
                rank = votes + 1e-6 * sim  # tie-break roles no neighbour voted for
            else:
                rank = sim * (0.5 + 0.5 * votes / max(votes.max(), 1e-9))
        else:
            rank = sim
        score = np.where(mask, rank, -1)
        top = np.argsort(-score) if category else np.argsort(-score)[: max(limit * 3, 30)]
        results = []
        user_set = set(usable)
        user_level = level_for_years(years)
        for rid in top:
            if score[rid] <= 0:
                break
            rid = int(rid)
            core_idx, core_p, core_w = self._core(rid)
            have = [i for i, s in enumerate(core_idx) if s in user_set]
            miss = [i for i, s in enumerate(core_idx) if s not in user_set]
            # explanation: contribution of each user skill to the cosine
            wrow = self.Wn[rid]
            wmap = dict(zip(wrow.indices.tolist(), wrow.data.tolist()))
            contrib = []
            for s in usable:
                c = float(u[0, s]) * wmap.get(s, 0.0)
                if c > 0:
                    contrib.append((s, c))
            tot = sum(c for _, c in contrib) or 1.0
            contrib.sort(key=lambda x: -x[1])
            # reach: coverage after learning the 3 most valuable missing core skills
            gain3 = float(core_w[miss[:3]].sum()) if miss else 0.0
            denom = float(self.denom[rid]) or 1.0
            lv = self.level_n[rid]
            res = {
                **self.role_brief(rid),
                "similarity": float(sim[rid]),
                "match": float(self.calibrate(sim[rid])),
                "coverage": float(cov[rid]),
                "coverage_after_3": float(min(1.0, cov[rid] + gain3 / denom)),
                "core_total": int(len(core_idx)),
                "core_have": int(len(have)),
                "matched": [{**self.skill_brief(int(core_idx[i])), "prevalence": float(core_p[i])} for i in have[:12]],
                "missing": [{**self.skill_brief(int(core_idx[i])), "prevalence": float(core_p[i])} for i in miss[:8]],
                "drivers": [{"id": int(s), "name": self.s_names[s], "share": c / tot} for s, c in contrib[:6]],
                "levels": {LEVELS[i]: int(lv[i]) for i in range(len(LEVELS)) if lv[i]},
                "requirements": self._fit_requirements(rid, education, years),
            }
            if user_level:
                res["at_your_level_share"] = float(lv[LEVELS.index(user_level)] / max(1, lv.sum()))
            if category:
                cats = [self.s_cats[int(s)] for s in core_idx[:10]]
                if category not in cats:
                    continue
            results.append(res)
            if len(results) >= limit:
                break
        return {"results": results, "used_skills": [self.skill_brief(s) for s in usable],
                "ignored_skills": [self.skill_brief(s) for s in sids if not self.match_mask[s]],
                "user_level": user_level, "method": method}

    def gap_by_category(self, rid: int, sids: Iterable[int], top: int = 8) -> list[dict]:
        """Per skill area: share of the role's core demand, and how much of it the user covers (radar chart)."""
        owned = set(int(s) for s in sids)
        core_idx, core_p, core_w = self._core(rid)
        req: dict[str, float] = {}
        have: dict[str, float] = {}
        for s, w in zip(core_idx, core_w):
            c = self.s_cats[int(s)]
            req[c] = req.get(c, 0.0) + float(w)
            if int(s) in owned:
                have[c] = have.get(c, 0.0) + float(w)
        total = sum(req.values()) or 1.0
        cats = sorted(req, key=lambda c: -req[c])[:top]
        return [{"category": c, "required": req[c] / total, "have": have.get(c, 0.0) / total,
                 "covered": have.get(c, 0.0) / req[c]} for c in cats]

    def sample_postings(self, n: int = 12, seed: int = 7) -> list[dict]:
        rng = np.random.default_rng(seed)
        idx = rng.choice(self.ev_X.shape[0], size=min(n, self.ev_X.shape[0]), replace=False)
        out = []
        for i in idx:
            i = int(i)
            sk = [self.s_names[s] for s in self.ev_X[i].indices if self.match_mask[s]]
            out.append({"title": self.ev["title"][i], "company": self.ev["company"][i],
                        "role": self.r_names[int(self.ev["role"][i])], "level": self.ev["level"][i],
                        "skills": ", ".join(sk[:12])})
        return out

    # ================================================================== role profile
    def role_similarities(self, rid: int, k: int = 8) -> list[dict]:
        sims = np.asarray((self.Wn[rid] @ self.WnT).todense()).ravel()
        sims[rid] = -1
        sims[~self.r_eligible] = -1
        top = np.argsort(-sims)[:k]
        return [{**self.role_brief(int(r)), "similarity": float(sims[r])} for r in top if sims[r] > 0]

    def postings_like(self, sids: list[int], rid: Optional[int] = None, k: int = 6) -> list[dict]:
        pool = self.ev_by_role.get(rid) if rid is not None else None
        if pool is not None and len(pool) == 0:
            return []
        if sids:
            u = self.user_vector(sids)
            M = self.ev_Xw[pool] if pool is not None else self.ev_Xw
            sims = np.asarray((M @ u.T).todense()).ravel()
            order = np.argsort(-sims)[:k]
            idx = (pool[order] if pool is not None else order)
            sims_sel = sims[order]
        else:
            idx = pool[:k] if pool is not None else np.arange(k)
            sims_sel = [None] * len(idx)
        user = set(int(s) for s in sids)
        out = []
        for i, sm in zip(idx, sims_sel):
            i = int(i)
            row = self.ev_X[i]
            sk = sorted(row.indices.tolist(), key=lambda s: -self.idf[s] * self.match_mask[s])
            sk = [s for s in sk if self.match_mask[s]]
            out.append({
                "title": self.ev["title"][i], "company": self.ev["company"][i], "link": self.ev["link"][i],
                "level": self.ev["level"][i], "role": self.role_brief(int(self.ev["role"][i])),
                "similarity": None if sm is None else float(sm),
                "match": None if sm is None else float(self.calibrate(sm)),
                "skills": [{"id": s, "name": self.s_names[s], "have": s in user} for s in sk[:14]],
                "education": EDU_NAMES[int(self.ev["edu"][i])] if int(self.ev["edu"][i]) else None,
                "years": int(self.ev["exp"][i]) or None,
            })
        return out

    def role_profile(self, rid: int, sids: Optional[list[int]] = None, level: Optional[str] = None,
                     education: Optional[int] = None, years: Optional[float] = None) -> dict:
        if not 0 <= rid < self.R:
            raise KeyError("role not found")
        sids = [int(s) for s in (sids or []) if 0 <= int(s) < self.V]
        user = set(sids)
        n = int(self.r_n[rid])
        lv_counts = self.level_n[rid]
        # level-specific prevalence if requested & available
        base_idx, base_p = self.prevalence_row(rid)
        idx, p, n_used = base_idx, base_p, n
        if level in LEVELS:
            li = LEVELS.index(level)
            ln = int(lv_counts[li])
            row = self.rl_counts[rid * len(LEVELS) + li]
            if ln >= 30 and row.nnz:
                idx, p, n_used = row.indices, row.data / ln, ln
        order = np.argsort(-p)
        global_share = self.s_df / self.n_postings
        groups: dict[str, list] = {"skills": [], "soft": [], "credential": [], "education": [], "benefit": [],
                                   "requirement": []}
        for j in order:
            s = int(idx[j])
            t = self.s_types[s]
            g = "skills" if t == "hard" else t
            if g not in groups or len(groups[g]) >= (60 if g == "skills" else 20):
                continue
            pj = float(p[j])
            if pj < 0.02:
                continue
            groups[g].append({**self.skill_brief(s), "prevalence": pj,
                              "lift": float(pj / max(global_share[s], 1e-9)), "have": s in user})
        # category mix of the role's hard + soft demand (weighted by prevalence)
        cat_mix: dict[str, float] = {}
        for item in groups["skills"][:40]:
            cat_mix[item["category"]] = cat_mix.get(item["category"], 0) + item["prevalence"]
        tot = sum(cat_mix.values()) or 1
        cat_mix_list = sorted(({"category": c, "share": v / tot} for c, v in cat_mix.items()), key=lambda x: -x["share"])
        # level comparison: entry-ish vs senior-ish deltas
        level_shift = self._level_shift(rid)
        edu = self.r_edu[rid]
        exp = self.r_exp[rid]
        fit = None
        usable = [s for s in sids if self.match_mask[s]]
        if usable:
            _, sim, cov = self._scores(usable)
            fit = {"similarity": float(sim[rid]), "match": float(self.calibrate(sim[rid])), "coverage": float(cov[rid])}
        return {
            **self.role_brief(rid),
            "level_view": level if n_used != n else None,
            "level_postings": n_used,
            "groups": groups,
            "category_mix": cat_mix_list[:8],
            "levels": [{"level": LEVELS[i], "postings": int(lv_counts[i])} for i in range(len(LEVELS))],
            "education": {"distribution": [{"level": EDU_NAMES[i], "postings": int(edu[i])} for i in range(1, 6)],
                          "not_stated": int(edu[0])},
            "experience": {"histogram": [{"years": i, "postings": int(exp[i])} for i in range(1, 16)],
                           "over_15": int(exp[16:].sum()), "not_stated": int(exp[0])},
            "requirements_fit": self._fit_requirements(rid, education, years),
            "companies": [{"name": c, "postings": int(k)} for c, k in self.r_companies[rid] if not is_job_board(c)][:8],
            "related_roles": self.role_similarities(rid),
            "level_shift": level_shift,
            "fit": fit,
            "postings_sample": self.postings_like(sids, rid, k=6),
        }

    def _level_shift(self, rid: int) -> Optional[dict]:
        """Which skills become more / less common between junior and senior postings."""
        L = len(LEVELS)
        junior = [LEVELS.index("Entry"), LEVELS.index("Mid")]
        senior = [LEVELS.index("Senior"), LEVELS.index("Lead"), LEVELS.index("Manager"), LEVELS.index("Director+")]
        jn = int(self.level_n[rid, junior].sum())
        sn = int(self.level_n[rid, senior].sum())
        if jn < 30 or sn < 30:
            return None
        def agg(levels):
            vec = None
            for li in levels:
                row = self.rl_counts[rid * L + li]
                vec = row if vec is None else vec + row
            return vec.toarray().ravel()
        jv, sv = agg(junior) / jn, agg(senior) / sn
        if jv.sum() == 0 or sv.sum() == 0:
            return None
        delta = sv - jv
        delta[~self.match_mask] = 0
        up = np.argsort(-delta)[:8]
        down = np.argsort(delta)[:6]
        fmt = lambda s: {**self.skill_brief(int(s)), "junior": float(jv[s]), "senior": float(sv[s]),
                         "delta": float(delta[s])}
        return {"junior_postings": jn, "senior_postings": sn,
                "rises": [fmt(s) for s in up if delta[s] > 0.02],
                "falls": [fmt(s) for s in down if delta[s] < -0.02]}

    # ================================================================== learning plan
    def bridges(self, target: int, owned: set[int], k: int = 3) -> list[dict]:
        """Owned skills that most often co-occur with the target skill (an easier on-ramp)."""
        out = []
        for s in owned:
            r = self.co_row[s] if s < len(self.co_row) else -1
            if r < 0:
                continue
            hits = np.nonzero(self.co_idx[r] == target)[0]
            if len(hits):
                h = hits[0]
                out.append({"id": int(s), "name": self.s_names[s], "lift": float(self.co_lift[r, h]),
                            "together": int(self.co_cnt[r, h])})
        out.sort(key=lambda x: -x["lift"])
        return out[:k]

    def plan(self, rid: int, sids: list[int], education: Optional[int] = None, years: Optional[float] = None,
             steps: int = 10) -> dict:
        sids = [s for s in dict.fromkeys(int(s) for s in sids) if 0 <= s < self.V and self.match_mask[s]]
        owned = set(sids)
        idx, p = self.prevalence_row(rid)
        m = self.match_mask[idx] & (p >= 0.04)
        cand = [(int(s), float(pp)) for s, pp in zip(idx[m], p[m]) if int(s) not in owned]
        cand.sort(key=lambda x: -x[1] * self.idf[x[0]])
        cand = cand[:45]
        wrow = self.Wn[rid].toarray().ravel()

        def cos(skills: list[int]) -> float:
            if not skills:
                return 0.0
            w = self.idf[skills]
            return float((w * wrow[skills]).sum() / np.linalg.norm(w))

        crow = self.Wc[rid].toarray().ravel()
        cden = float(self.denom[rid]) or 1.0

        def cov(skills: list[int]) -> float:
            return float(crow[skills].sum() / cden) if skills else 0.0

        current = list(sids)
        start_sim, start_cov = cos(current), cov(current)
        trajectory = [{"step": 0, "skill": None, "similarity": start_sim, "match": float(self.calibrate(start_sim)),
                       "coverage": start_cov}]
        chosen = []
        pool = dict(cand)
        cur_sim, cur_cov = start_sim, start_cov
        for step in range(1, steps + 1):
            # objective: gain in core coverage (what employers ask for most) + gain in profile similarity
            best, best_obj, best_sim, best_cov = None, -1.0, 0.0, 0.0
            for s in pool:
                sv, cv = cos(current + [s]), cov(current + [s])
                obj = (cv - cur_cov) + (sv - cur_sim)
                if obj > best_obj:
                    best, best_obj, best_sim, best_cov = s, obj, sv, cv
            if best is None:
                break
            current.append(best)
            prev = float(pool.pop(best))
            chosen.append((best, prev, best_sim, best_cov))
            cur_sim, cur_cov = best_sim, best_cov
            trajectory.append({"step": step, "skill": self.s_names[best], "similarity": best_sim,
                               "match": float(self.calibrate(best_sim)), "coverage": best_cov})
        items = []
        prev_match, prev_cov = trajectory[0]["match"], start_cov
        for s, prev, sv, cv in chosen:
            match = float(self.calibrate(sv))
            tier = "core" if prev >= 0.30 else "important" if prev >= 0.12 else "differentiator"
            items.append({**self.skill_brief(s), "prevalence": prev, "tier": tier, "match_after": match,
                          "match_gain": match - prev_match, "coverage_after": cv, "coverage_gain": cv - prev_cov,
                          "bridges": self.bridges(s, owned), "links": learning_links(self.s_names[s])})
            prev_match, prev_cov = match, cv
        phases = [
            {"name": "Foundation", "description": "Core requirements that appear in a large share of postings.",
             "items": [it for it in items if it["tier"] == "core"]},
            {"name": "Strengthen", "description": "Frequently requested skills that round out your profile.",
             "items": [it for it in items if it["tier"] == "important"]},
            {"name": "Stand out", "description": "Less common but distinctive skills that set candidates apart.",
             "items": [it for it in items if it["tier"] == "differentiator"]},
        ]
        quick_wins = sorted([it for it in items if it["bridges"]], key=lambda it: -max(b["lift"] for b in it["bridges"]))[:4]
        notes = []
        req = self._fit_requirements(rid, education, years)
        if req["education"] and education is not None and education > 0 and req["education"].get("meets_share", 1) < 0.5:
            notes.append({"kind": "education", "text": f"Most postings that state an education requirement ask for "
                          f"{req['education']['typical']} or higher."})
        if req["experience"] and years is not None and req["experience"].get("meets_share", 1) < 0.5:
            notes.append({"kind": "experience", "text": f"The median stated experience requirement is "
                          f"{req['experience']['median_years']} years; consider adjacent or more junior roles first."})
        creds = []
        for s, pp in zip(idx, p):
            if self.s_types[int(s)] == "credential" and pp >= 0.08 and int(s) not in owned:
                creds.append({**self.skill_brief(int(s)), "prevalence": float(pp)})
        creds.sort(key=lambda x: -x["prevalence"])
        return {"role": self.role_brief(rid), "trajectory": trajectory, "phases": phases, "quick_wins": quick_wins,
                "credentials": creds[:6], "notes": notes, "requirements": req,
                "start": trajectory[0], "end": trajectory[-1]}

    # ================================================================== skill profile
    def skill_profile(self, sid: int, sids: Optional[list[int]] = None) -> dict:
        if not 0 <= sid < self.V:
            raise KeyError("skill not found")
        col = self.counts_csc[:, sid]
        roles_idx = col.indices
        cnts = col.data
        prev = cnts / np.maximum(self.r_n[roles_idx], 1)
        elig = self.r_eligible[roles_idx]
        by_count = np.argsort(-np.where(elig, cnts, -1))[:12]
        big = elig & (self.r_n[roles_idx] >= 150)
        by_share = np.argsort(-np.where(big, prev, -1))[:12]
        related = []
        r = self.co_row[sid]
        if r >= 0:
            for j, c, l in zip(self.co_idx[r], self.co_cnt[r], self.co_lift[r]):
                if j < 0:
                    continue
                related.append({**self.skill_brief(int(j)), "together": int(c), "lift": float(l),
                                "p_given": float(c / max(1, self.s_df[sid]))})
        aliases = sorted(a for a, full in self.aliases.items() if full == self.s_keys[sid])[:12]
        owned = set(int(s) for s in (sids or []))
        return {
            **self.skill_brief(sid),
            "rank": int(sid) + 1,
            "aliases": aliases,
            "top_roles_by_volume": [{**self.role_brief(int(roles_idx[i])), "count": int(cnts[i]),
                                     "prevalence": float(prev[i])} for i in by_count if elig[i]],
            "top_roles_by_share": [{**self.role_brief(int(roles_idx[i])), "count": int(cnts[i]),
                                    "prevalence": float(prev[i])} for i in by_share if big[i]],
            "related": [dict(x, have=x["id"] in owned) for x in related[:20]],
            "links": learning_links(self.s_names[sid]),
        }

    # ================================================================== comparison
    def compare(self, rids: list[int], sids: Optional[list[int]] = None) -> dict:
        rids = [r for r in dict.fromkeys(int(r) for r in rids) if 0 <= r < self.R][:4]
        user = set(int(s) for s in (sids or []))
        union: dict[int, float] = {}
        prev_by_role = []
        for r in rids:
            idx, p = self.prevalence_row(r)
            m = self.match_mask[idx]
            d = dict(zip(idx[m].tolist(), p[m].tolist()))
            prev_by_role.append(d)
            for s, pp in sorted(d.items(), key=lambda x: -x[1])[:14]:
                union[s] = max(union.get(s, 0), pp)
        skills = sorted(union, key=lambda s: -sum(d.get(s, 0) for d in prev_by_role))[:30]
        matrix = [{**self.skill_brief(s), "have": s in user, "values": [float(d.get(s, 0)) for d in prev_by_role]}
                  for s in skills]
        sim = []
        for a in range(len(rids)):
            row = np.asarray((self.Wn[rids[a]] @ self.Wn[rids].T).todense()).ravel()
            sim.append([float(x) for x in row])
        fit = None
        if user and any(self.match_mask[s] for s in user):
            _, simu, cov = self._scores([s for s in user if self.match_mask[s]])
            fit = [{"match": float(self.calibrate(simu[r])), "coverage": float(cov[r])} for r in rids]
        summaries = []
        for r in rids:
            req = self._fit_requirements(r, None, None)
            lv = self.level_n[r]
            summaries.append({**self.role_brief(r), "requirements": req,
                              "levels": {LEVELS[i]: int(lv[i]) for i in range(len(LEVELS)) if lv[i]},
                              "top_companies": [c for c, _ in self.r_companies[r] if not is_job_board(c)][:3]})
        return {"roles": summaries, "skills": matrix, "similarity": sim, "fit": fit}

    # ================================================================== text analysis
    def parse_text(self, text: str) -> dict:
        hits = self.extractor.extract(text, mode="resume")
        edu, edu_ev = detect_education(text)
        yrs = detect_resume_years(text)
        skills = [{**self.skill_brief(h.sid), "mentions": h.count, "snippet": h.snippet,
                   "forms": sorted(h.forms)[:3]} for h in hits]
        return {"skills": skills, "education": {"level": edu, "name": EDU_NAMES[edu], "evidence": edu_ev},
                "experience": yrs, "characters": len(text), "words": len(text.split())}

    def jd_match(self, jd_text: str, sids: list[int], resume_text: Optional[str] = None) -> dict:
        hits = self.extractor.extract(jd_text, mode="jd")
        jd_sids = [h.sid for h in hits if self.match_mask[h.sid]]
        user = set(int(s) for s in sids)
        resume_low = (resume_text or "").lower()
        items = []
        total_w = have_w = 0.0
        for h in hits:
            s = h.sid
            if not self.match_mask[s]:
                continue
            w = float(self.idf[s]) * (0.5 if h.preferred_only else 1.0)
            have = s in user
            total_w += w
            have_w += w if have else 0
            in_resume = None
            if resume_text:
                in_resume = any(f.lower() in resume_low for f in h.forms) or self.s_names[s].lower() in resume_low
            items.append({**self.skill_brief(s), "mentions": h.count, "required": not h.preferred_only,
                          "have": have, "in_resume": in_resume, "weight": w, "snippet": h.snippet,
                          "jd_wording": sorted(h.forms)[0] if h.forms else self.s_names[s]})
        items.sort(key=lambda x: (not x["required"], -x["weight"]))
        # what role does this JD look like?
        inferred = []
        if jd_sids:
            u, sim, cov = self._scores(jd_sids)
            sim = np.where(self.r_eligible, sim, -1)
            for r in np.argsort(-sim)[:3]:
                if sim[r] > 0:
                    inferred.append({**self.role_brief(int(r)), "similarity": float(sim[r]),
                                     "match": float(self.calibrate(sim[r]))})
        typical_missing = []
        if inferred:
            rid = inferred[0]["id"]
            core_idx, core_p, _ = self._core(rid, 0.2)
            jd_set = set(jd_sids)
            for s, pp in zip(core_idx, core_p):
                if int(s) not in jd_set:
                    typical_missing.append({**self.skill_brief(int(s)), "prevalence": float(pp),
                                            "have": int(s) in user})
        req_edu, req_edu_ev = detect_required_education(jd_text)
        req_years = detect_required_years(jd_text)
        required = [x for x in items if x["required"]]
        preferred = [x for x in items if not x["required"]]
        score = have_w / total_w if total_w else 0.0
        req_cov = (sum(1 for x in required if x["have"]) / len(required)) if required else None
        return {
            "score": score,
            "required_coverage": req_cov,
            "required": required, "preferred": preferred,
            "inferred_roles": inferred,
            "typical_not_in_jd": typical_missing[:10],
            "requirements": {"education": {"level": req_edu, "name": EDU_NAMES[req_edu], "evidence": req_edu_ev},
                             "years": req_years},
            "keywords_missing_from_resume": [x for x in items if x["have"] and x["in_resume"] is False],
            "n_skills_found": len(items),
        }

    # ================================================================== market overview
    @lru_cache(maxsize=1)
    def insights(self) -> dict:
        def top_of(t: str, k: int = 15):
            out = []
            for i in range(self.V):
                if self.s_types[i] == t:
                    out.append(self.skill_brief(i))
                    if len(out) >= k:
                        break
            return out
        cat_tot: dict[str, int] = {}
        for i in range(min(self.V, 5000)):
            if self.s_types[i] == "hard":
                cat_tot[self.s_cats[i]] = cat_tot.get(self.s_cats[i], 0) + int(self.s_df[i])
        tot = sum(cat_tot.values()) or 1
        top_roles = [self.role_brief(int(r)) for r in self._sugg_roles if self.r_eligible[r]][:20]
        lv = self.glob["levels"]
        edu = self.glob["edu"]
        # most distinctive (high-lift) skills among large roles - "signature skills"
        signature = []
        for r in [x["id"] for x in top_roles[:12]]:
            idx, p = self.prevalence_row(r)
            m = self.match_mask[idx] & (p >= 0.15)
            if not m.any():
                continue
            lift = p[m] / (self.s_df[idx[m]] / self.n_postings)
            j = int(np.argmax(lift))
            s = int(idx[m][j])
            signature.append({"role": self.role_brief(r), "skill": self.skill_brief(s), "prevalence": float(p[m][j]),
                              "lift": float(lift[j])})
        return {
            "totals": {"postings": self.n_postings, "skills": self.V, "roles": self.R,
                       "companies": int(self.card.get("n_companies", 0))},
            "top_hard": top_of("hard", 20), "top_soft": top_of("soft", 12), "top_credentials": top_of("credential", 12),
            "top_benefits": top_of("benefit", 10), "top_requirements": top_of("requirement", 10),
            "categories": sorted(({"category": c, "share": v / tot} for c, v in cat_tot.items() if c != "Other"),
                                 key=lambda x: -x["share"]),
            "top_roles": top_roles,
            "levels": [{"level": l, "postings": int(lv.get(l, 0))} for l in LEVELS],
            "education": [{"level": EDU_NAMES[i], "postings": int(edu[i])} for i in range(6)],
            "top_companies": [{"name": c, "postings": int(k)} for c, k in self.glob["top_companies"]
                              if not is_job_board(c)][:15],
            "signature": signature,
        }
