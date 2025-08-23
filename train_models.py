import os
import io
import re
import json
import argparse
from pathlib import Path
from typing import List, Dict, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.neighbors import NearestNeighbors
from sklearn.linear_model import LogisticRegression
import joblib


CANONICAL_COLS = {
    "job_title": {"job_title", "title", "position", "role", "job", "designation"},
    "industry": {"industry", "sector", "domain", "function"},
    "experience_level": {"experience_level", "seniority", "level", "experience", "exp"},
    "skills": {"skills", "skill", "skill_list", "skills_list", "required_skills", "keywords", "tags", "competencies"},
}


def _canonical_map(columns: List[str]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    originals = list(columns)

    def norm(s: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", s.lower())

    cols_norm = {norm(c): c for c in originals}
    cols_tokens = {c: set(re.findall(r"[a-zA-Z0-9]+", c.lower())) for c in originals}

    for canon, candidates in CANONICAL_COLS.items():
        for cand in candidates:
            n = norm(cand)
            for cnorm, orig in cols_norm.items():
                if n == cnorm:
                    mapping[canon] = orig
                    break
            if canon in mapping:
                break

    if "job_title" not in mapping:
        for c in originals:
            toks = cols_tokens[c]
            if {"title", "role", "position", "designation"} & toks or "jobtitle" in norm(c) or "jobrole" in norm(c):
                mapping["job_title"] = c
                break

    if "skills" not in mapping:
        for c in originals:
            toks = cols_tokens[c]
            if {"skill", "skills", "keywords", "tags", "competencies"} & toks or "skill" in norm(c):
                mapping["skills"] = c
                break

    if "industry" not in mapping:
        for c in originals:
            toks = cols_tokens[c]
            if {"industry", "sector", "domain", "function"} & toks:
                mapping["industry"] = c
                break

    if "experience_level" not in mapping:
        for c in originals:
            toks = cols_tokens[c]
            if {"experience", "seniority", "level", "exp"} & toks or "experiencelevel" in norm(c):
                mapping["experience_level"] = c
                break

    return mapping


def _split_skills(text: str) -> List[str]:
    if not isinstance(text, str) or not text.strip():
        return []
    return [p.strip() for p in re.split(r"[,;|]", text) if p.strip()]


def _normalize_skills_cell(text: str) -> str:
    seen = set()
    out = []
    for s in _split_skills(text):
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append(s)
    return ", ".join(out)


def _prettify_title(val: str) -> str:
    s = str(val or "").strip()
    if not s:
        return s
    # If looks like URL, try to extract last path segment
    if "://" in s or "/" in s:
        try:
            # strip query/fragment
            s2 = s.split("?")[0].split("#")[0]
            part = s2.rstrip("/").split("/")[-1]
            # Remove ID prefixes like 'jobs/view/senior-data-scientist-123456'
            part = re.sub(r"-?\d+$", "", part)
            part = part.replace("-", " ").replace("_", " ")
            part = re.sub(r"\s+", " ", part).strip()
            if part:
                return part.title()
        except Exception:
            pass
    return s


def sniff_columns(path: str) -> List[str]:
    with open(path, "rb") as f:
        df = pd.read_csv(f, nrows=1, engine="python", sep=None, dtype=str)
        return list(df.columns)


def load_dataset(path: str, sample_size: int, overrides: Optional[Dict[str, str]] = None) -> pd.DataFrame:
    target_rows = max(200, int(sample_size))
    overrides = overrides or {}

    def _read_stream(f):
        head = pd.read_csv(f, nrows=5, on_bad_lines="skip", engine="python", sep=None)
        mapping = _canonical_map(list(head.columns))
        # Apply any user overrides by name
        for k in ["job_title", "skills", "industry", "experience_level"]:
            v = overrides.get(k)
            if v and v in head.columns:
                mapping[k] = v
        needed = [mapping.get("job_title"), mapping.get("industry"), mapping.get("experience_level"), mapping.get("skills")]
        usecols = [c for c in needed if c]
        # If header detection failed, try header=None mode and pick columns heuristically
        if not mapping.get("job_title") or not mapping.get("skills"):
            if hasattr(f, "seek"):
                f.seek(0)
            head2 = pd.read_csv(f, nrows=200, on_bad_lines="skip", engine="python", sep=None, header=None, dtype=str)
            # Apply overrides by index if provided
            ov_title = overrides.get("job_title")
            ov_sk = overrides.get("skills")
            if isinstance(ov_title, int) and ov_title in head2.columns:
                mapping["job_title"] = ov_title
            if isinstance(ov_sk, int) and ov_sk in head2.columns:
                mapping["skills"] = ov_sk
            # Heuristic: skills column is the one with the highest fraction of rows containing comma/semicolon/pipe
            cand_scores = {}
            for c in head2.columns:
                s = head2[c].dropna().astype(str)
                if s.empty:
                    continue
                frac = (s.str.contains(r"[,;|]", regex=True)).mean()
                avg_len = s.str.len().mean()
                cand_scores[c] = (frac, avg_len)
            if cand_scores:
                skills_col = max(cand_scores.items(), key=lambda kv: (kv[1][0], kv[1][1]))[0]
                mapping["skills"] = skills_col
            # Job title: pick a non-skills column with text and lower avg length
            jt_scores = {}
            for c in head2.columns:
                if c == mapping.get("skills"):
                    continue
                s = head2[c].dropna().astype(str)
                if s.empty:
                    continue
                frac_sep = (s.str.contains(r"[,;|]", regex=True)).mean()
                uniq = s.nunique()
                avg_len = s.str.len().mean()
                jt_scores[c] = (-(frac_sep), -uniq, avg_len)
            if jt_scores:
                job_col = max(jt_scores.items(), key=lambda kv: kv[1])[0]
                mapping["job_title"] = job_col
            if not mapping.get("job_title") or not mapping.get("skills"):
                cols_now = sniff_columns(path)
                raise ValueError(
                    "Dataset must contain job title and skills columns (could not infer).\n"
                    f"Detected columns: {cols_now}.\n"
                    "You can rerun with --title-col and --skills-col to specify column names."
                )
            # We'll read only the selected columns by index
            usecols = [mapping.get("job_title"), mapping.get("industry"), mapping.get("experience_level"), mapping.get("skills")]
            usecols = [c for c in usecols if c is not None]
            if hasattr(f, "seek"):
                f.seek(0)
            chunks = []
            total = 0
            for ch in pd.read_csv(f, usecols=usecols, on_bad_lines="skip", engine="python", sep=None, header=None, dtype=str, chunksize=50000):
                chunks.append(ch)
                total += len(ch)
                if total >= target_rows:
                    break
            df = pd.concat(chunks, ignore_index=True)
            # Rename integer columns to canonical names
            rename_map = {}
            for canon, col in mapping.items():
                if col in df.columns:
                    rename_map[col] = canon
            df = df.rename(columns=rename_map)
            
            # Ensure all canonical columns exist
            for canon in ["job_title", "industry", "experience_level", "skills"]:
                if canon not in df.columns:
                    df[canon] = ""
            # Normalize below
        else:
            if hasattr(f, "seek"):
                f.seek(0)
            chunks = []
            total = 0
            for ch in pd.read_csv(f, usecols=usecols, on_bad_lines="skip", engine="python", sep=None, chunksize=50000):
                chunks.append(ch)
                total += len(ch)
                if total >= target_rows:
                    break
            df = pd.concat(chunks, ignore_index=True)
            df = df.rename(columns={v: k for k, v in mapping.items() if v in df.columns})
        if hasattr(f, "seek"):
            f.seek(0)

        for c in ["job_title", "industry", "experience_level", "skills"]:
            if c in df.columns:
                df[c] = df[c].astype(str)
        # If many titles look like URLs, prettify them
        if "job_title" in df.columns:
            sample = df["job_title"].dropna().astype(str)
            url_frac = (sample.str.contains(r"://|/", regex=True)).mean() if not sample.empty else 0.0
            if url_frac >= 0.5:
                df["job_title"] = df["job_title"].apply(_prettify_title)
        df["skills"] = df["skills"].apply(_normalize_skills_cell)
        df = df[(df["job_title"].str.strip() != "") & (df["skills"].str.strip() != "")]
        return df

    with open(path, "rb") as f:
        return _read_stream(f)


def build_vectorizer(skills_corpus: List[str]) -> TfidfVectorizer:
    vec = TfidfVectorizer(analyzer=skill_analyzer, min_df=2)
    vec.fit(skills_corpus)
    return vec


def skill_analyzer(text: str):
    return [t.strip().lower() for t in re.split(r"[,;|]", text) if t.strip()]

# Ensure the pickled reference points to 'train_models.skill_analyzer', not '__main__.skill_analyzer'
try:
    skill_analyzer.__module__ = "train_models"  # type: ignore[attr-defined]
except Exception:
    pass


def cluster_top_titles(km: KMeans, titles: List[str]) -> Dict[int, List[Tuple[str, int]]]:
    labels = km.labels_
    groups: Dict[int, Dict[str, int]] = {}
    for lab, t in zip(labels, titles):
        d = groups.setdefault(lab, {})
        d[t] = d.get(t, 0) + 1
    top = {lab: sorted(cnt.items(), key=lambda x: x[1], reverse=True)[:10] for lab, cnt in groups.items()}
    return top


def main():
    parser = argparse.ArgumentParser(description="Train and save jobfit models")
    parser.add_argument("--rows", type=int, default=50000, help="Rows to sample for training")
    parser.add_argument("--data", type=str, default="job_skills.csv", help="Path to dataset CSV")
    parser.add_argument("--title-col", type=str, default=None, help="Column name for job title or integer index (0-based)")
    parser.add_argument("--skills-col", type=str, default=None, help="Column name for skills or integer index (0-based)")
    parser.add_argument("--industry-col", type=str, default=None, help="Optional column name for industry")
    parser.add_argument("--experience-col", type=str, default=None, help="Optional column name for experience level")
    args = parser.parse_args()

    root = Path(os.path.dirname(__file__))
    data_path = root / args.data
    if not data_path.exists():
        raise SystemExit(f"Dataset not found: {data_path}")

    print(f"Loading dataset from {data_path} (rows ~{args.rows})...")
    # Build overrides mapping
    overrides: Dict[str, str] = {}
    for key, aval in {
        "job_title": args.title_col,
        "skills": args.skills_col,
        "industry": args.industry_col,
        "experience_level": args.experience_col,
    }.items():
        if aval is None:
            continue
        # If the value looks like an int, pass as int index
        try:
            idx = int(aval)
            overrides[key] = idx  # type: ignore
        except Exception:
            overrides[key] = aval

    # Print detected columns to help debugging
    try:
        cols = sniff_columns(str(data_path))
        print(f"Detected columns: {cols}")
    except Exception as e:
        print(f"Could not sniff columns early: {e}")

    df = load_dataset(str(data_path), sample_size=args.rows, overrides=overrides)
    print(f"Loaded {len(df)} rows")

    print("Building TF-IDF vectorizer...")
    vec = build_vectorizer(df["skills"].tolist())
    X = vec.transform(df["skills"].tolist())
    titles = df["job_title"].astype(str).tolist()

    arts = root / "artifacts"
    arts.mkdir(exist_ok=True)

    meta = {
        "n_train": int(len(df)),
        "titles": titles,
    }

    # KMeans
    k = max(8, min(200, max(8, int(np.sqrt(len(df)) // 2))))
    print(f"Training KMeans with k={k}...")
    km = KMeans(n_clusters=k, n_init=10, random_state=42)
    km.fit(X)
    # Ensure JSON-serializable keys
    kmeans_top = cluster_top_titles(km, titles)
    kmeans_top_serializable = {str(int(k)): [(str(t), int(c)) for (t, c) in lst] for k, lst in kmeans_top.items()}
    meta["kmeans"] = {"cluster_top_titles": kmeans_top_serializable}
    joblib.dump(km, arts / "kmeans.joblib")

    # Nearest Neighbors
    n_neighbors = min(25, max(5, int(np.log2(len(df)) + 5)))
    print(f"Fitting NearestNeighbors (n={n_neighbors})...")
    knn = NearestNeighbors(n_neighbors=n_neighbors, metric="cosine")
    knn.fit(X)
    joblib.dump(knn, arts / "knn.joblib")

    # Logistic Regression on frequent titles
    print("Training LogisticRegression on frequent titles...")
    vc = pd.Series(titles).value_counts()
    keep = set(vc.head(min(50, max(10, int(np.sqrt(len(vc)))))).index)
    df_clf = df[df["job_title"].isin(keep)].copy()
    Xc = vec.transform(df_clf["skills"].tolist())
    yc = df_clf["job_title"].astype(str).values
    if len(set(yc)) >= 2:
        clf = LogisticRegression(max_iter=1000)
        clf.fit(Xc, yc)
        meta["logreg"] = {"classes": clf.classes_.tolist()}
        joblib.dump(clf, arts / "logreg.joblib")
    else:
        print("Skipping LogReg due to insufficient class diversity.")

    # Save vectorizer + meta
    joblib.dump(vec, arts / "vectorizer.joblib")
    (arts / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    print(f"Artifacts saved to {arts}")


if __name__ == "__main__":
    main()
