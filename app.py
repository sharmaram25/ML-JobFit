import os
import io
import re
import json
import html as _html
from pathlib import Path
from typing import List, Dict, Tuple, Optional

import numpy as np
import hashlib
import pandas as pd
import streamlit as st
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.neighbors import NearestNeighbors
from sklearn.linear_model import LogisticRegression
from sklearn.utils import shuffle
import plotly.express as px
import plotly.graph_objects as go
import joblib
import importlib
import sys

# Ensure custom analyzer used by pre-trained vectorizer is importable
try:
    sys.path.insert(0, os.path.dirname(__file__))
    import train_models  # provides skill_analyzer for unpickling
except Exception:
    train_models = None  # type: ignore

# Back-compat: define a local analyzer and register it on __main__ so old pickles that
# reference '__main__.skill_analyzer' can resolve when this script runs under Streamlit.
def skill_analyzer(text: str):
    return [t.strip().lower() for t in re.split(r"[,;|]", text) if t.strip()]

try:
    # Make available as attribute of the running main module
    sys.modules.get("__main__").skill_analyzer = skill_analyzer  # type: ignore[attr-defined]
except Exception:
    pass

try:
    # Also ensure train_models has the analyzer name for newer pickles
    if train_models is not None and not hasattr(train_models, "skill_analyzer"):
        setattr(train_models, "skill_analyzer", skill_analyzer)
except Exception:
    pass


# ============================
# App Config & Styling
# ============================
st.set_page_config(
    page_title="ML-Based Job Fit Analyzer",
    page_icon="🧭",
    layout="wide",
)

PRIMARY = "#2563eb"  # Tailwind blue-600
ACCENT = "#14b8a6"   # Teal-500

CUSTOM_CSS = f"""
<style>
/* Base */
html, body, [class*="css"]  {{
  font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, "Apple Color Emoji", "Segoe UI Emoji";
}}

/* Title styling */
.app-title h1 {{
  font-weight: 800;
  letter-spacing: -0.02em;
}}
.subtitle {{
  color: #475569;
  margin-top: -0.5rem;
}}

/* Prominent mode header */
.mode-title {{
    font-weight: 800;
    font-size: 1.15rem;
    letter-spacing: -0.01em;
    margin-bottom: 2px;
}}
.mode-current {{
    font-size: 1.05rem;
    color: #e5e7eb;
    font-weight: 700;
}}
.mode-help {{
    color: #94a3b8;
}}

/* Skill badge */
.badge {{
  display: inline-block;
  padding: 6px 10px;
  margin: 6px 8px 0 0;
  border-radius: 9999px;
  background: rgba(37, 99, 235, 0.07);
  color: {PRIMARY};
  border: 1px solid rgba(37, 99, 235, 0.15);
  font-size: 0.85rem;
  transition: transform .12s ease, background .12s ease;
}}
.badge:hover {{
  transform: translateY(-1px);
  background: rgba(20, 184, 166, 0.1);
  border-color: rgba(20, 184, 166, 0.35);
  color: {ACCENT};
}}

/* Card-ish container */
.card {{
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  padding: 1rem 1.25rem;
  background: white;
}}

.muted {{ color: #6b7280; }}

.section-title {{
  font-weight: 700;
  margin-bottom: 0.5rem;
}}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ============================
# Utilities
# ============================
CANONICAL_COLS = {
    "job_title": {"job_title", "title", "position", "role", "job", "designation", "job_link"},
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

    # First, try direct candidate matches (case-insensitive, with underscores and dashes variants)
    for canon, candidates in CANONICAL_COLS.items():
        for cand in candidates:
            n = norm(cand)
            for cnorm, orig in cols_norm.items():
                if n == cnorm:
                    mapping[canon] = orig
                    break
            if canon in mapping:
                break

    # Heuristic fallback if missing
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
    # Split on comma/semicolon/pipe
    parts = re.split(r"[,;|]", text)
    skills = []
    for p in parts:
        s = p.strip()
        if s:
            skills.append(s)
    return skills


def _skills_to_text(skills: List[str]) -> str:
    return ", ".join(skills)


def _normalize_skills_cell(text: str) -> str:
    skills = [s.strip() for s in _split_skills(text)]
    # De-duplicate while preserving order (stable)
    seen = set()
    dedup = []
    for s in skills:
        key = s.lower()
        if key not in seen:
            seen.add(key)
            dedup.append(s)
    return ", ".join(dedup)


def _prettify_title(val: str) -> str:
    s = str(val or "").strip()
    if not s:
        return s
    if "://" in s or "/" in s:
        try:
            s2 = s.split("?")[0].split("#")[0]
            part = s2.rstrip("/").split("/")[-1]
            part = re.sub(r"-?\d+$", "", part)
            part = part.replace("-", " ").replace("_", " ")
            part = re.sub(r"\s+", " ", part).strip()
            if part:
                return part.title()
        except Exception:
            pass
    return s


@st.cache_data(show_spinner=False)
def load_dataset(path: str, uploaded_bytes: Optional[bytes], sample_size: int) -> pd.DataFrame:
    """Load a potentially large CSV and return up to sample_size rows with canonical columns.

    Prefers uploaded file bytes; otherwise attempts path. Reads in chunks and stops when sample_size reached.
    """
    usecols = None
    target_rows = max(200, int(sample_size))

    def _read_stream(f, name_for_engine: str):
        # First pass to get columns (let pandas infer delimiter)
        df_head = pd.read_csv(f, nrows=5, on_bad_lines="skip", engine="python", sep=None)
        mapping = _canonical_map(list(df_head.columns))
        needed = [mapping.get("job_title"), mapping.get("industry"), mapping.get("experience_level"), mapping.get("skills")]
        usecols_local = [c for c in needed if c]
        if not mapping.get("job_title") or not mapping.get("skills"):
            raise ValueError("Dataset must contain job title and skills columns (detected heuristically).")

        # Rewind for chunked read
        if hasattr(f, "seek"):
            f.seek(0)

        chunks = []
        read_rows = 0
        for chunk in pd.read_csv(
            f,
            usecols=usecols_local,
            on_bad_lines="skip",
            engine="python",
            sep=None,
            chunksize=50000,
        ):
            chunks.append(chunk)
            read_rows += len(chunk)
            if read_rows >= target_rows:
                break
        df = pd.concat(chunks, ignore_index=True)
        # Rename to canonical
        df = df.rename(columns={v: k for k, v in mapping.items() if v in df.columns})
        # Clean types
        for c in ["job_title", "industry", "experience_level", "skills"]:
            if c in df.columns:
                df[c] = df[c].astype(str)
        # Prettify titles if many look like URLs
        if "job_title" in df.columns:
            sample = df["job_title"].dropna().astype(str)
            url_frac = (sample.str.contains(r"://|/", regex=True)).mean() if not sample.empty else 0.0
            if url_frac >= 0.5:
                df["job_title"] = df["job_title"].apply(_prettify_title)
        # Normalize skills
        df["skills"] = df["skills"].apply(_normalize_skills_cell)
        # Drop empty rows
        df = df[(df["job_title"].str.strip() != "") & (df["skills"].str.strip() != "")]
        return df

    if path and os.path.exists(path):
        with open(path, "rb") as f:
            return _read_stream(f, name_for_engine=os.path.basename(path))

    raise FileNotFoundError("No dataset provided. Place job_skills.csv in the app folder.")


def _artifacts_dir() -> Path:
    return Path(os.path.dirname(__file__)) / "artifacts"


def load_artifacts() -> Optional[Tuple[TfidfVectorizer, Dict[str, object], Dict]]:
    """Load pre-trained artifacts if present: vectorizer + models + metadata.

    Returns (vectorizer, models_by_name, meta) or None if not available.
    """
    art = _artifacts_dir()
    vec_p = art / "vectorizer.joblib"
    meta_p = art / "meta.json"
    models = {}
    if vec_p.exists() and meta_p.exists():
        last_err = None
        try:
            # Preload analyzer module if needed
            if train_models is None:
                importlib.import_module("train_models")
            vec = joblib.load(vec_p)
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            for name in ("kmeans", "knn", "logreg"):
                p = art / f"{name}.joblib"
                if p.exists():
                    try:
                        models[name] = joblib.load(p)
                    except Exception as e:
                        last_err = e
            if models:
                return vec, models, meta
        except Exception as e:
            last_err = e
        # expose error for UI
        try:
            st.session_state["artifacts_error"] = str(last_err) if last_err else "Unknown error"
        except Exception:
            pass
        return None
    return None


@st.cache_data(show_spinner=False)
def list_unique_skills(df: pd.DataFrame, top_k: int = 5000) -> List[str]:
    counts: Dict[str, int] = {}
    for skills in df["skills"].tolist():
        for s in _split_skills(skills):
            key = s.strip()
            if not key:
                continue
            counts[key] = counts.get(key, 0) + 1
    # Most frequent first
    return [k for k, _ in sorted(counts.items(), key=lambda x: x[1], reverse=True)[:top_k]]


def _default_categories() -> Dict[str, List[str]]:
    return {
        "Frontend": ["HTML", "CSS", "JavaScript", "React", "Vue", "Angular", "TypeScript", "Next.js", "Sass"],
        "Backend": ["Node", "Express", "Django", "Flask", "Spring", "Java", ".NET", "C#", "Go", "Rust", "PHP", "Ruby"],
        "Data": ["SQL", "Pandas", "NumPy", "Data Visualization", "Tableau", "Power BI", "Excel"],
        "AI/ML": ["Machine Learning", "Deep Learning", "Scikit-learn", "TensorFlow", "PyTorch", "NLP", "Computer Vision"],
        "Cloud": ["AWS", "Azure", "GCP", "Cloud", "Serverless"],
        "DevOps": ["Docker", "Kubernetes", "CI/CD", "Terraform", "Monitoring", "Ansible", "Jenkins"],
        "Mobile": ["Android", "iOS", "React Native", "Flutter", "Swift", "Kotlin"],
        "Security": ["Security", "Penetration", "OWASP", "SIEM", "IAM"],
        "Product": ["Agile", "Scrum", "Backlog", "Roadmap", "Stakeholder", "User Research"],
        "Design": ["Figma", "UI", "UX", "Wireframe", "Prototyping"],
        "Soft Skills": ["Communication", "Leadership", "Collaboration", "Problem Solving", "Time Management"],
    }


def categorize_skills(skills: List[str]) -> Dict[str, int]:
    cat_map = _default_categories()
    counts = {k: 0 for k in cat_map}
    for s in skills:
        s_low = s.lower()
        matched = False
        for cat, keys in cat_map.items():
            if any(k.lower() in s_low for k in keys):
                counts[cat] += 1
                matched = True
                break
        if not matched:
            # Put unmatched into Data by default if numeric/analysis clue, else Backend fallback
            if any(k in s_low for k in ["sql", "pandas", "numpy", "analysis", "excel"]):
                counts["Data"] += 1
            else:
                counts["Backend"] += 1
    return counts


@st.cache_resource(show_spinner=False)
def build_vectorizer(skills_corpus: List[str]) -> TfidfVectorizer:
    # Tokenize at comma boundaries; lowercase; strip
    def analyzer(text: str):
        return [t.strip().lower() for t in re.split(r"[,;|]", text) if t.strip()]

    vec = TfidfVectorizer(analyzer=analyzer, min_df=2)
    vec.fit(skills_corpus)
    return vec


@st.cache_resource(show_spinner=False)
def fit_models(df: pd.DataFrame, sample_size: int, model_choice: str, n_clusters: int = 50):
    """Fit vectorizer + chosen model on a sample for performance.

    Returns (vectorizer, fitted_model, model_meta)
    model_choice in {"KMeans", "NearestNeighbors", "LogReg"}
    """
    df_nonempty = df[(df["job_title"].str.strip() != "") & (df["skills"].str.strip() != "")]
    df_sample = df_nonempty
    if sample_size and len(df_nonempty) > sample_size:
        df_sample = df_nonempty.sample(sample_size, random_state=42)

    vec = build_vectorizer(df_sample["skills"].tolist())
    X = vec.transform(df_sample["skills"].tolist())
    titles = df_sample["job_title"].astype(str).tolist()

    meta = {"titles": titles, "n_train": int(len(df_sample))}

    if model_choice == "KMeans":
        k = max(8, min(n_clusters, max(8, int(np.sqrt(len(df_sample)) // 2))))
        model = KMeans(n_clusters=k, n_init=10, random_state=42)
        model.fit(X)
        meta["cluster_top_titles"] = _cluster_top_titles(model, titles)
    elif model_choice == "NearestNeighbors":
        # Index for fast nearest job postings
        model = NearestNeighbors(n_neighbors=min(25, max(5, int(np.log2(len(df_sample))+5))), metric="cosine")
        model.fit(X)
    else:  # LogReg
        # Collapse to top N frequent titles to keep it tractable
        vc = pd.Series(titles).value_counts()
        keep = set(vc.head(min(50, max(10, int(np.sqrt(len(vc))))) ).index)
        df_clf = df_sample[df_sample["job_title"].isin(keep)].copy()
        Xc = vec.transform(df_clf["skills"].tolist())
        yc = df_clf["job_title"].astype(str).values
        if len(set(yc)) < 2:
            # Fallback
            model = NearestNeighbors(n_neighbors=10, metric="cosine").fit(X)
            model_choice = "NearestNeighbors"
        else:
            clf = LogisticRegression(max_iter=1000, n_jobs=None, verbose=0)
            clf.fit(Xc, yc)
            model = clf
            meta["classes"] = clf.classes_.tolist()

    return vec, model, {"choice": model_choice, **meta}


def _cluster_top_titles(km: KMeans, titles: List[str]) -> Dict[int, List[Tuple[str, int]]]:
    labels = km.labels_
    groups: Dict[int, Dict[str, int]] = {}
    for lab, t in zip(labels, titles):
        d = groups.setdefault(lab, {})
        d[t] = d.get(t, 0) + 1
    top = {lab: sorted(cnt.items(), key=lambda x: x[1], reverse=True)[:10] for lab, cnt in groups.items()}
    return top


def recommend_roles(vec: TfidfVectorizer, model, model_meta: Dict, user_skills: List[str], top_n: int = 5) -> List[Tuple[str, float]]:
    text = _skills_to_text(user_skills)
    Xq = vec.transform([text])
    choice = model_meta.get("choice")
    if choice == "KMeans":
        label = model.predict(Xq)[0]
        top = model_meta.get("cluster_top_titles", {}).get(label, [])
        # Convert counts to scores
        total = sum(c for _, c in top) or 1
        return [(t, c/total) for t, c in top[:top_n]]
    elif choice == "NearestNeighbors":
        dists, idxs = model.kneighbors(Xq, return_distance=True)
        idxs = idxs[0].tolist()
        scores: Dict[str, float] = {}
        titles = model_meta["titles"]
        for dist, idx in zip(dists[0], idxs):
            title = titles[idx]
            score = 1 - float(dist)  # cosine similarity proxy
            scores[title] = max(scores.get(title, 0.0), score)
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return ranked[:top_n]
    else:  # LogReg
        try:
            proba = model.predict_proba(Xq)[0]
            classes = model_meta.get("classes", model.classes_)
            pairs = list(zip(classes, proba))
            pairs.sort(key=lambda x: x[1], reverse=True)
            return pairs[:top_n]
        except Exception:
            # Fallback to decision function if available
            if hasattr(model, "decision_function"):
                scores = model.decision_function(Xq)[0]
                classes = model_meta.get("classes", [])
                pairs = list(zip(classes, scores))
                pairs.sort(key=lambda x: x[1], reverse=True)
                return pairs[:top_n]
            return []


def aggregate_skills_for_role(df: pd.DataFrame, role: str, industry: Optional[str], exp_level: Optional[str], top_k: int = 50) -> List[Tuple[str, int]]:
    q = df.copy()
    if industry:
        q = q[q["industry"].str.contains(re.escape(industry), case=False, na=False)]
    if exp_level:
        q = q[q["experience_level"].str.contains(re.escape(exp_level), case=False, na=False)]
    # Match role by contains; if no direct matches, try fuzzy contains by words
    mask = q["job_title"].str.contains(re.escape(role), case=False, na=False)
    if not mask.any():
        tokens = [t for t in re.split(r"\s+", role.strip()) if len(t) > 2]
        if tokens:
            rx = "|".join(map(re.escape, tokens))
            mask = q["job_title"].str.contains(rx, case=False, na=False)
    q = q[mask]
    counts: Dict[str, int] = {}
    for skills in q["skills"].tolist():
        for s in _split_skills(skills):
            key = s.strip()
            if key:
                counts[key] = counts.get(key, 0) + 1
    return sorted(counts.items(), key=lambda x: x[1], reverse=True)[:top_k]


def skill_gap(user_skills: List[str], required_skills: List[str]) -> Tuple[List[str], List[str]]:
    user_set = {s.lower() for s in user_skills}
    req_set = {s.lower() for s in required_skills}
    missing = [s for s in required_skills if s.lower() not in user_set]
    overlap = [s for s in required_skills if s.lower() in user_set]
    return overlap, missing


def learning_links_for(skill: str) -> List[Tuple[str, str]]:
    q = re.sub(r"\s+", "+", skill.strip())
    return [
        ("Google", f"https://www.google.com/search?q=learn+{q}"),
        ("YouTube", f"https://www.youtube.com/results?search_query=learn+{q}"),
        ("Coursera", f"https://www.coursera.org/search?query={q}"),
        ("freeCodeCamp", f"https://www.freecodecamp.org/news/search/?query={q}"),
        ("Kaggle", f"https://www.kaggle.com/search?q={q}"),
    ]


def _render_badges(skills: List[str]):
    html = "".join([f"<span class='badge'>{_html.escape(str(s))}</span>" for s in skills])
    st.markdown(html, unsafe_allow_html=True)


def _plot_skill_categories(skills: List[str], title: str, key: Optional[str] = None):
    cats = categorize_skills(skills)
    df = pd.DataFrame({"Category": list(cats.keys()), "Count": list(cats.values())})
    df = df.sort_values("Count", ascending=False)
    fig = px.bar(df, x="Category", y="Count", title=title, color="Category", color_discrete_sequence=px.colors.qualitative.Set2)
    fig.update_layout(showlegend=False, height=350, margin=dict(l=10, r=10, t=40, b=10))
    if key is None:
        digest = hashlib.sha1(("|".join(skills) + "::" + str(title)).encode()).hexdigest()[:10]
        key = f"plot_cat_{digest}"
    st.plotly_chart(fig, use_container_width=True, key=key)


def _plot_skill_gap_radar(user_sk: List[str], req_sk: List[str], key: Optional[str] = None):
    cat_user = categorize_skills(user_sk)
    cat_req = categorize_skills(req_sk)
    cats = list(cat_req.keys())
    user_vals = [cat_user.get(c, 0) for c in cats]
    req_vals = [cat_req.get(c, 0) for c in cats]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(r=req_vals, theta=cats, fill='toself', name='Required', line_color=PRIMARY))
    fig.add_trace(go.Scatterpolar(r=user_vals, theta=cats, fill='toself', name='You', line_color=ACCENT))
    fig.update_layout(polar=dict(radialaxis=dict(visible=True)), showlegend=True, height=430, margin=dict(l=10, r=10, t=10, b=10))
    if key is None:
        digest = hashlib.sha1(("|".join(user_sk) + "::" + "|".join(req_sk)).encode()).hexdigest()[:10]
        key = f"plot_radar_{digest}"
    st.plotly_chart(fig, use_container_width=True, key=key)


# ============================
# UI
# ============================
st.markdown("""
<div class="app-title">
  <h1>ML-Based Job Fit Analyzer</h1>
  <div class="subtitle">Discover suitable career paths or skills needed for your desired job</div>
</div>
""", unsafe_allow_html=True)

st.divider()

# Prominent mode switch header
with st.container(border=True):
    c_left, c_right = st.columns([6, 1])
    with c_right:
        toggle_val = st.toggle("Switch mode", value=True, key="mode_toggle")
    mode = "My Profile → Career Path Suggestions" if toggle_val else "Desired Job → Skills Needed"
    with c_left:
        st.markdown("<div class='mode-title'>Mode</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='mode-current'>{mode}</div>", unsafe_allow_html=True)
        st.markdown("<div class='mode-help'>Toggle to switch between 'Skills Needed' and 'Career Path Recommendations'.</div>", unsafe_allow_html=True)

with st.sidebar:
    st.header("Settings")
    sample_size = st.slider("Rows to sample for training", min_value=200, max_value=50000, value=5000, step=500)
    model_choice = st.selectbox("ML model (for recommendations)", ["KMeans", "NearestNeighbors", "LogReg"], index=0)
    n_clusters = st.slider("KMeans: number of clusters (approx)", min_value=8, max_value=200, value=50, step=2)
    st.caption("Larger samples improve quality but use more memory/compute.")
    arts = load_artifacts()
    art_dir = _artifacts_dir()
    expected = [art_dir/"vectorizer.joblib", art_dir/"kmeans.joblib", art_dir/"knn.joblib", art_dir/"logreg.joblib", art_dir/"meta.json"]
    if arts:
        st.success("Using pre-trained models from artifacts/", icon="✅")
    else:
        if all(p.exists() for p in expected):
            st.warning("Artifacts found on disk but failed to load. Try Clear cache and refresh.", icon="⚠️")
            err = st.session_state.get("artifacts_error")
            if err:
                with st.expander("Show load error details"):
                    st.code(err)
            if st.button("Clear app caches and reload"):
                st.cache_data.clear()
                st.cache_resource.clear()
                st.rerun()
        else:
            st.info("No pre-trained models found. The app will train on the fly (cached).", icon="ℹ️")


# Load data (always from bundled/provided dataset)
DATA_PATH = os.path.join(os.path.dirname(__file__), "job_skills.csv")
uploaded_bytes = None  # Upload removed by design

data_load_error = None
df: Optional[pd.DataFrame] = None
try:
    df = load_dataset(DATA_PATH, uploaded_bytes, sample_size)
except Exception as e:
    data_load_error = str(e)

if data_load_error:
    st.warning("Main dataset could not be used. Falling back to bundled sample dataset for demo.")
    # Try bundled sample as fallback
    SAMPLE_PATH = os.path.join(os.path.dirname(__file__), "sample_job_skills.csv")
    if os.path.exists(SAMPLE_PATH):
        try:
            df = load_dataset(SAMPLE_PATH, None, sample_size=1000)
            st.info("Using bundled sample dataset. Place job_skills.csv to use your full data.")
        except Exception as e2:
            st.error(f"Failed to load sample dataset: {e2}")
    else:
        st.stop()


# Common helpers based on df
all_industries = sorted(list(pd.Series(df.get("industry", pd.Series(dtype=str))).dropna().astype(str).unique())) if "industry" in df.columns else []
all_exp_levels = sorted(list(pd.Series(df.get("experience_level", pd.Series(dtype=str))).dropna().astype(str).unique())) if "experience_level" in df.columns else []
all_titles = sorted(list(pd.Series(df.get("job_title", pd.Series(dtype=str))).dropna().astype(str).unique())) if "job_title" in df.columns else []

# Try to load pre-trained artifacts once (after data)
loaded = load_artifacts()

# Build skill vocabulary
if df is not None:
    try:
        skill_vocab = list_unique_skills(df, top_k=5000)
    except Exception:
        skill_vocab = []
else:
    skill_vocab = []

# If dataset missing/limited but artifacts exist, derive vocab from vectorizer
if (not skill_vocab) and loaded:
    vec, _models, _meta = loaded
    try:
        vocab = getattr(vec, 'get_feature_names_out', lambda: [])()
        skill_vocab = sorted({s.strip().title() for s in vocab if isinstance(s, str) and s.strip()})
    except Exception:
        pass

## loaded variable is defined earlier


if mode == "Desired Job → Skills Needed":
    c1, c2 = st.columns([1.2, 1])

    with c1:
        st.subheader("Desired Job → Skills Needed")
        # Provide both a text input and a selectbox for convenience
        role_col1, role_col2 = st.columns([2, 1])
        with role_col1:
            role_text = st.text_input("Enter desired role", placeholder="e.g., Data Scientist, Frontend Developer")
        with role_col2:
            role_pick = st.selectbox("Or pick a role", options=[""] + all_titles, index=0)
        chosen_role = role_pick if role_pick else role_text

        ind = st.selectbox("Industry (optional)", options=[""] + all_industries, index=0)
        exp = st.selectbox("Experience Level (optional)", options=[""] + all_exp_levels, index=0)

        if chosen_role:
            with st.spinner("Finding key skills..."):
                top_pairs = aggregate_skills_for_role(df, chosen_role, ind or None, exp or None, top_k=60)
                skills_ranked = [s for s, _ in top_pairs]

            st.markdown("<div class='section-title'>Required Skills</div>", unsafe_allow_html=True)
            _render_badges(skills_ranked[:40])

            c11, c12 = st.columns(2)
            with c11:
                _plot_skill_categories(skills_ranked[:30], title="Skill Category Distribution", key="cat_required")
            with c12:
                st.markdown("<div class='section-title'>Learning Resources (top 6)</div>", unsafe_allow_html=True)
                rec_skills = skills_ranked[:6]
                for s in rec_skills:
                    links = learning_links_for(s)
                    with st.expander(f"Learn {s}"):
                        for name, url in links:
                            st.write(f"- [{name}]({url})")
        else:
            st.info("Type a role or pick one from the list to see required skills.")

    with c2:
        st.subheader("Dataset Snapshot")
        st.caption("Random sample of the data in use")
        st.dataframe(df.sample(min(10, len(df)), random_state=42), use_container_width=True, hide_index=True)

else:
    st.subheader("My Profile → Career Path Suggestions")
    c1, c2 = st.columns([1.1, 1])

    with c1:
        st.markdown("<div class='section-title'>Your Profile</div>", unsafe_allow_html=True)
        user_skills = st.multiselect("Your skills", options=skill_vocab, help="Start typing to search skills from dataset")
        edu_level = st.selectbox("Education level", ["", "High School", "Diploma", "Bachelor's", "Master's", "PhD"])  # optional input
        pref_industry = st.selectbox("Industry/Domain preference (optional)", [""] + all_industries if all_industries else [""])
        years_exp = st.number_input("Years of experience", min_value=0.0, max_value=50.0, value=2.0, step=0.5)

        st.markdown("<div class='muted'>Model will use your selected skills primarily; other fields may help filtering.</div>", unsafe_allow_html=True)

        # Show training info
        if loaded:
            st.caption(f"Using pre-trained artifacts (n_train ~{loaded[2].get('n_train', 'N')})")

        if user_skills:
            with st.spinner("Generating recommendations..."):
                if loaded:
                    vec, models_by_name, meta_all = loaded
                    # Choose model according to selection if available, else fallback in priority order
                    name_map = {
                        "KMeans": "kmeans",
                        "NearestNeighbors": "knn",
                        "LogReg": "logreg",
                    }
                    chosen_key = name_map.get(model_choice)
                    model = models_by_name.get(chosen_key) or models_by_name.get("kmeans") or models_by_name.get("knn") or models_by_name.get("logreg")
                    # Build a meta similar to fit_models output
                    meta = {"choice": model_choice, "titles": meta_all.get("titles", [])}
                    if chosen_key == "kmeans" and "kmeans" in meta_all:
                        raw = meta_all["kmeans"].get("cluster_top_titles", {})
                        # keys were saved as strings; map to int keys
                        try:
                            meta["cluster_top_titles"] = {int(k): v for k, v in raw.items()}
                        except Exception:
                            meta["cluster_top_titles"] = raw
                    if chosen_key == "logreg" and "logreg" in meta_all:
                        meta["classes"] = meta_all["logreg"].get("classes", [])
                else:
                    vec, model, meta = fit_models(df, sample_size=sample_size, model_choice=model_choice, n_clusters=n_clusters)
                recs = recommend_roles(vec, model, meta, user_skills, top_n=5)

            st.markdown("<div class='section-title'>Top Recommendations</div>", unsafe_allow_html=True)
            for title, score in recs:
                with st.container(border=True):
                    st.write(f"**{title}** ")
                    st.progress(min(1.0, max(0.0, float(score))), text=f"Match score: {score:.2f}")
                    with st.expander("Details"):
                        top_pairs = aggregate_skills_for_role(df, title, pref_industry or None, None, top_k=30)
                        req_skills = [s for s, _ in top_pairs]
                        overlap, missing = skill_gap(user_skills, req_skills)
                        st.write("Overlap:")
                        _render_badges(overlap)
                        st.write("Missing:")
                        _render_badges(missing)
                        _plot_skill_gap_radar(user_skills, req_skills, key=f"radar_{title}")
        else:
            st.info("Add a few of your skills to see personalized role suggestions.")

    with c2:
        st.markdown("<div class='section-title'>Download Report</div>", unsafe_allow_html=True)
        report_rows = []
        if 'recs' in locals() and user_skills:
            for title, score in recs:
                top_pairs = aggregate_skills_for_role(df, title, pref_industry or None, None, top_k=30)
                req_skills = [s for s, _ in top_pairs]
                overlap, missing = skill_gap(user_skills, req_skills)
                report_rows.append({
                    "recommended_title": title,
                    "score": float(score),
                    "overlap_skills": ", ".join(overlap),
                    "missing_skills": ", ".join(missing),
                })
        rep_df = pd.DataFrame(report_rows)
        if not rep_df.empty:
            csv_bytes = rep_df.to_csv(index=False).encode("utf-8")
            st.download_button("Download CSV report", data=csv_bytes, file_name="jobfit_recommendations.csv", mime="text/csv")
        else:
            st.caption("Generate recommendations to enable report download.")

        st.divider()
        st.subheader("Data & Model Notes")
        st.write("- TF-IDF vectorization over skill lists")
        st.write("- Model options: KMeans clusters, Nearest Neighbors, or Logistic Regression on frequent roles")
        st.write("- Caching enabled for faster repeated runs")


st.divider()
st.caption("Tip: Increase the training sample size in the sidebar for potentially better results. Caching helps with large files (~1.3M rows).")
