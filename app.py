"""JobFit — career intelligence from 1.3M real job postings.

    streamlit run app.py

Build the index once first: `python -m jobfit build --data job_skills.csv`
(or try the bundled demo data: `python -m jobfit build --data sample_job_skills.csv`).
"""

from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
st.set_page_config(page_title="JobFit · Career Intelligence", page_icon="🎯", layout="wide",
                   initial_sidebar_state="expanded")

from jobfit.engine import IndexMissing  # noqa: E402
from jobfit.ui import components as C  # noqa: E402
from jobfit.ui import state as S  # noqa: E402
from jobfit.ui.theme import inject  # noqa: E402
from jobfit.ui.views import (compare, home, insights, jd, matches, method, plan, profile, report,  # noqa: E402
                             roles, skills)

inject()
st.logo(str(HERE / "assets" / "logo_full.svg"), icon_image=str(HERE / "assets" / "logo.svg"), size="large")

# ------------------------------------------------------------------ index
try:
    engine = S.get_engine()
except IndexMissing as exc:
    C.show(C.card(
        C.eyebrow("One-time setup", "info") + '<div class="jf-title">Build the market index</div>'
        '<p class="jf-t2" style="margin-top:10px">JobFit learns from real job postings. Download <b>job_skills.csv</b> from the '
        'Kaggle dataset “1.3M LinkedIn Jobs &amp; Skills (2024)”, place it in the project folder and run:</p>'
        '<pre style="padding:12px;border-radius:10px;background:var(--surface-2)">python -m jobfit build</pre>'
        '<p class="jf-t2">No dataset at hand? Try the bundled demo data: <code>python -m jobfit build --data sample_job_skills.csv</code></p>'
        + C.callout(C.esc(str(exc)))))
    st.stop()

# ------------------------------------------------------------------ navigation
P = {
    "home": st.Page(home.render, title="Overview", icon=":material/space_dashboard:", url_path="overview", default=True),
    "profile": st.Page(profile.render, title="My Profile", icon=":material/person:", url_path="profile"),
    "matches": st.Page(matches.render, title="Career Matches", icon=":material/target:", url_path="matches"),
    "plan": st.Page(plan.render, title="Learning Plan", icon=":material/route:", url_path="plan"),
    "jd": st.Page(jd.render, title="Job Description Match", icon=":material/description:", url_path="jd-match"),
    "roles": st.Page(roles.render, title="Role Explorer", icon=":material/explore:", url_path="roles"),
    "skills": st.Page(skills.render, title="Skill Explorer", icon=":material/layers:", url_path="skills"),
    "compare": st.Page(compare.render, title="Compare Roles", icon=":material/view_column:", url_path="compare"),
    "insights": st.Page(insights.render, title="Market Insights", icon=":material/insights:", url_path="insights"),
    "method": st.Page(method.render, title="Method & Accuracy", icon=":material/verified:", url_path="method"),
    "report": st.Page(report.render, title="My Report", icon=":material/print:", url_path="report"),
}
S.PAGES.update(P)
nav = st.navigation({
    "Analyze": [P["home"], P["profile"], P["matches"], P["plan"], P["jd"]],
    "Explore": [P["roles"], P["skills"], P["compare"], P["insights"]],
    "Trust": [P["method"], P["report"]],
})

# ------------------------------------------------------------------ sidebar
prof = S.profile()
with st.sidebar:
    if prof["skills"]:
        bits = [f"{len(prof['skills'])} skills"]
        if prof["education"]:
            bits.append(C.EDU[prof["education"]])
        if prof["years"] is not None:
            bits.append(f"{prof['years']:g} yrs")
        C.show(C.callout(f"<b>Your profile</b><br>{C.esc(' · '.join(bits))}", "good", "user"))
    else:
        C.show(C.callout("Add your skills or upload a resume to unlock matches and plans.", "", "user"))
    if st.button("Edit profile" if prof["skills"] else "Build my profile", use_container_width=True,
                 type="secondary" if prof["skills"] else "primary"):
        S.go("profile")

    q = st.text_input("Quick search", placeholder="Search roles & skills…", label_visibility="collapsed",
                      key="quick_q")
    if q.strip():
        rs = engine.suggest_roles(q, 4)
        ss = engine.suggest_skills(q, 4)
        for r in rs:
            if st.button(f"💼 {r['name']} · {C.compact(r['postings'])}", key=S.key("qr", r["id"]), use_container_width=True):
                S.go("roles", role_id=r["id"])
        for s_ in ss:
            if st.button(f"🧩 {s_['name']} · {C.compact(s_['postings'])}", key=S.key("qs", s_["id"]), use_container_width=True):
                S.go("skills", skill_id=s_["id"])
        if not rs and not ss:
            st.caption("No matches.")
    c = engine.card
    st.caption(f"🔒 Resumes are processed in memory and never stored.  \n"
               f"Index: {C.compact(c['n_postings'])} postings · {c['n_roles']:,} roles · built "
               f"{c['built_at'][:10]}")

nav.run()
S.sync_url()
