import streamlit as st

from .. import components as C
from .. import state as S

FEATURES = [
    ("target", "Career matches", "Ranked roles that fit your skills, with the evidence behind every score.", "matches"),
    ("route", "Learning plan", "What to learn first for a target role, and which of your skills each step builds on.", "plan"),
    ("file", "Job description match", "Paste any job ad: required vs. preferred skills you have and lack.", "jd"),
    ("compass", "Role explorer", "What employers really ask for, how it changes with seniority, who hires.", "roles"),
    ("columns", "Compare roles", "Up to four roles side by side, with your overlap.", "compare"),
    ("chart", "Market insights", "The most demanded skills, credentials, benefits and employers.", "insights"),
]


def _best_eval(e) -> dict:
    ev = e.card["evaluation"]
    return ev.get(e.best_method) or ev["best"]


def _demo() -> str:
    bars = "".join(
        f'<div style="margin-top:9px"><div class="jf-row jf-between" style="font-size:12.5px"><span>{n}</span>'
        f'<span class="jf-muted">{C.pct(v)} of postings</span></div>{C.meter(v)}</div>'
        for n, v in [("Data Visualization", 0.48), ("Data Analysis", 0.67), ("R", 0.24)])
    return (
        '<div class="jf-hero-vis"><div class="jf-demo"><div class="jf-row jf-between"><div><div class="jf-tag">Example match</div>'
        '<div style="font-size:17px;font-weight:680;margin-top:3px">Data Analyst</div>'
        '<div class="jf-muted" style="font-size:12.5px">based on 1,366 postings</div></div>' + C.gauge(92, 76, 8) + '</div>'
        '<div style="margin-top:10px">' + C.chips([C.chip(n, "have", small=True) for n in ("SQL", "Python", "Tableau", "Power BI")]
                                              + [C.chip(n, "miss", small=True) for n in ("Data Visualization", "R")]) + '</div></div>'
        '<div class="jf-demo"><div class="jf-row jf-between"><b style="font-size:13.5px">Learning plan</b>'
        + C.badge("44% → 79% coverage", "good") + '</div>' + bars + '</div></div>')


def render():
    e = S.get_engine()
    c = e.card
    p = S.profile()
    has = S.has_profile()
    C.show(
        '<div class="jf-hero jf-reveal"><div class="jf-hero-in"><div>'
        + C.eyebrow(f"Career intelligence from {C.compact(c['n_postings'])} real job postings", "sparkles")
        + '<h1>Know exactly where you <span class="jf-grad">fit</span> — and what to learn next.</h1>'
        '<p class="lead">Upload your resume or list your skills. JobFit compares you with what employers actually ask for, '
        'explains every score, and builds a learning plan you can trust.</p>'
        '<div class="jf-proof">'
        f'<span>{C.icon("lock", 14)} Resume never stored</span>'
        f'<span>{C.icon("shield", 14)} Accuracy tested on held-out postings</span>'
        f'<span>{C.icon("eye", 14)} Every score explained</span></div></div>' + _demo() + '</div></div>')
    b1, b2, _ = st.columns([1.3, 1.3, 4])
    if b1.button("✏️  Update my profile" if has else "📄  Analyze my resume", type="primary", use_container_width=True):
        S.go("profile")
    if b2.button("🎯  See my matches" if has else "🧭  Explore a role", use_container_width=True):
        S.go("matches" if has else "roles")

    cols = st.columns(4)
    tiles = [("Job postings analyzed", C.compact(c["n_postings"]), "LinkedIn, 2024", "database"),
             ("Distinct roles", f"{c['n_roles']:,}", "with 50+ postings each", "briefcase"),
             ("Canonical skills", C.compact(c["n_skills"]), f"merged from {C.compact(c['n_skill_keys_raw'])} raw variants", "layers"),
             ("Top-5 accuracy", C.pct(_best_eval(e)["all_skills"]["top5"]), f"on {c['evaluation']['n_test']:,} held-out postings", "shield")]
    for col, t in zip(cols, tiles):
        with col:
            C.show(C.stat(*t))

    if has:
        rec = e.recommend(p["skills"], p["education"], p["years"], limit=3)
        if rec["results"]:
            C.show(C.h("Your snapshot", "target"))
            cols = st.columns(3)
            for i, (col, r) in enumerate(zip(cols, rec["results"])):
                with col:
                    C.show(C.card(
                        f'<div class="jf-row jf-between" style="align-items:flex-start"><div style="min-width:0">'
                        f'<div class="jf-tag">#{i + 1} match</div><div class="jf-name" style="margin:3px 0 6px">{C.esc(r["name"])}</div>'
                        f'{C.conf_badge(r["confidence"])}</div>{C.gauge(r["match"], 70, 7)}</div>'
                        f'<div style="margin-top:12px">{C.chips([C.chip(m["name"], "miss", small=True) for m in r["missing"][:3]])}</div>'))
                    if st.button("Open role", key=S.key("home_r", r["id"]), use_container_width=True):
                        S.go("roles", role_id=r["id"])
            if p["target"] is not None:
                C.show(C.callout(f"<b>Target role:</b> {C.esc(e.r_names[p['target']])} — continue your learning plan.", "", "flag"))
                if st.button("Continue learning plan →"):
                    S.go("plan", plan_role=p["target"])

    C.show(C.h("What you can do", "zap"))
    for row in (FEATURES[:3], FEATURES[3:]):
        cols = st.columns(3)
        for col, (ic, title, desc, page) in zip(cols, row):
            with col:
                C.show(C.card(f'<div class="jf-feature"><div class="ficon">{C.icon(ic, 19)}</div><b>{title}</b><p>{desc}</p></div>'))
                if st.button(f"Open {title.lower()} →", key=S.key("feat", page), use_container_width=True):
                    S.go(page)

    C.show(C.h("How it works", "info"))
    steps = [("1", "Normalize the market", "Titles are cleaned (company names, shifts, seniority stripped) and 2.5M raw skill spellings are merged into canonical skills."),
             ("2", "Profile every role", "Each role gets a skill-demand profile: how often each skill appears in its postings, weighted by how distinctive it is."),
             ("3", "Match & explain", "Your skills are compared to every profile. Scores are calibrated against real postings and validated on held-out data.")]
    cols = st.columns(3)
    for col, (n, t, d) in zip(cols, steps):
        with col:
            C.show(C.card(f'<div class="jf-row">{C.badge(n, "accent")}<b>{t}</b></div><p class="jf-t2" style="margin:10px 0 0">{d}</p>'))
