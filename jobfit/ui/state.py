"""Engine loading, per-session profile state and page navigation."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Optional

import streamlit as st

from ..engine import Engine

ROOT = Path(__file__).resolve().parents[2]
INDEX_DIR = Path(os.environ.get("JOBFIT_INDEX_DIR", ROOT / "artifacts"))
PAGES: dict = {}


@st.cache_resource(show_spinner="Loading the market index (first start only)…")
def get_engine() -> Engine:
    return Engine(INDEX_DIR)


@st.cache_data(show_spinner=False)
def skill_options(_build_id: str, limit: int = 20000) -> list[int]:
    e = get_engine()
    return [i for i in range(e.V) if e.s_types[i] in ("hard", "soft", "credential")][:limit]


@st.cache_data(show_spinner=False)
def role_options(_build_id: str) -> list[int]:
    e = get_engine()
    return sorted(range(e.R), key=lambda r: -e.r_n[r])


def build_tag(e: Engine) -> str:
    return hashlib.sha1(e.build_id.encode()).hexdigest()[:6]


# ------------------------------------------------------------------ profile
def _empty() -> dict:
    return {"skills": [], "education": None, "years": None, "resume_text": None, "resume_name": None,
            "target": None, "saved": [], "recent": [], "parsed": None, "compare": []}


def profile() -> dict:
    """Session profile, restored from the URL on first load so a refresh or shared link keeps it."""
    if "profile" not in st.session_state:
        p = _empty()
        q = st.query_params
        try:
            e = get_engine()
            if q.get("b") == build_tag(e):
                p["skills"] = [int(x) for x in q.get("s", "").split(".") if x.isdigit() and int(x) < e.V]
                p["saved"] = [int(x) for x in q.get("sv", "").split(".") if x.isdigit() and int(x) < e.R]
                t = q.get("t", "")
                p["target"] = int(t) if t.isdigit() and int(t) < e.R else None
            ed = q.get("e", "")
            p["education"] = int(ed) if ed.isdigit() and int(ed) <= 5 else None
            y = q.get("y", "")
            p["years"] = float(y) if y.replace(".", "", 1).isdigit() else None
        except Exception:
            pass
        st.session_state.profile = p
    return st.session_state.profile


def sync_url() -> None:
    """Mirror the profile into the URL (only ids & numbers - never resume text)."""
    p = profile()
    try:
        e = get_engine()
    except Exception:
        return
    want = {}
    if p["skills"]:
        want["s"] = ".".join(map(str, p["skills"]))
    if p["saved"]:
        want["sv"] = ".".join(map(str, p["saved"]))
    if p["target"] is not None:
        want["t"] = str(p["target"])
    if p["education"] is not None:
        want["e"] = str(p["education"])
    if p["years"] is not None:
        want["y"] = f"{p['years']:g}"
    if want:
        want["b"] = build_tag(e)
    current = {k: st.query_params.get(k) for k in ("s", "sv", "t", "e", "y", "b")}
    if {k: v for k, v in current.items() if v} != want:
        for k in ("s", "sv", "t", "e", "y", "b"):
            if k in want:
                st.query_params[k] = want[k]
            elif k in st.query_params:
                del st.query_params[k]


def body() -> dict:
    p = profile()
    return {"sids": list(p["skills"]), "education": p["education"], "years": p["years"]}


def add_skill(sid: int) -> bool:
    p = profile()
    if sid in p["skills"]:
        return False
    p["skills"] = p["skills"] + [int(sid)]
    return True


def remove_skill(sid: int) -> None:
    p = profile()
    p["skills"] = [s for s in p["skills"] if s != sid]


def toggle_saved(rid: int) -> bool:
    p = profile()
    if rid in p["saved"]:
        p["saved"] = [r for r in p["saved"] if r != rid]
        return False
    p["saved"] = p["saved"] + [rid]
    return True


def remember_role(rid: int) -> None:
    p = profile()
    p["recent"] = [rid] + [r for r in p["recent"] if r != rid][:7]


def reset() -> None:
    st.session_state.profile = _empty()


# ------------------------------------------------------------------ navigation
def go(page: str, **state) -> None:
    for k, v in state.items():
        st.session_state[k] = v
    st.switch_page(PAGES[page])


def toast(msg: str, ic: str = "✅") -> None:
    st.toast(msg, icon=ic)


def key(*parts) -> str:
    return "k_" + "_".join(str(p) for p in parts)


def has_profile() -> bool:
    return bool(profile()["skills"])


def sel_role(default: Optional[int] = None) -> Optional[int]:
    return st.session_state.get("role_id", default)
