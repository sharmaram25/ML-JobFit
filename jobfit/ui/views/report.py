import json
from datetime import date

import pandas as pd
import streamlit as st

from .. import components as C
from .. import state as S


def _markdown(e, p, rec, plan) -> str:
    lines = [f"# JobFit career report", f"_{date.today():%B %d, %Y} · based on {e.n_postings:,} job postings_", "", "## Profile"]
    bg = []
    if p["education"]:
        bg.append(f"Education: {C.EDU[p['education']]}")
    if p["years"] is not None:
        bg.append(f"Experience: {p['years']:g} years")
    if bg:
        lines.append(" · ".join(bg))
    lines += ["", "**Skills:** " + ", ".join(e.s_names[s] for s in p["skills"]), "", "## Top career matches", "",
              "| # | Role | Match | Core coverage | Postings | Key gaps |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(rec["results"], 1):
        lines.append(f"| {i} | {r['name']} | {round(r['match'])} | {C.pct(r['coverage'])} | {r['postings']:,} | "
                     + ", ".join(m["name"] for m in r["missing"][:4]) + " |")
    if plan:
        lines += ["", f"## Learning plan: {plan['role']['name']}",
                  f"Core coverage {C.pct(plan['start']['coverage'])} → {C.pct(plan['end']['coverage'])} "
                  f"(match {round(plan['start']['match'])} → {round(plan['end']['match'])})", ""]
        for i, it in enumerate([it for ph in plan["phases"] for it in ph["items"]], 1):
            builds = ", ".join(b["name"] for b in it["bridges"]) or "new area"
            lines.append(f"{i}. **{it['name']}** ({it['tier']}, in {C.pct(it['prevalence'])} of postings) — builds on {builds}")
    if p["saved"]:
        lines += ["", "## Saved roles", ", ".join(e.r_names[r] for r in p["saved"])]
    lines += ["", "---", "Match (0–100) compares your skills with each role's skill-demand profile, calibrated against real postings. "
              "Core coverage is the weighted share of skills that appear in at least 10% of a role's postings. Scores measure skill "
              "overlap only — not salary, location or hiring likelihood. Data: LinkedIn postings (2024)."]
    return "\n".join(lines)


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Report", "file") + '<div class="jf-title">Your career report</div>')
    if not S.has_profile():
        C.show(C.empty("file", "Nothing to report yet", "Build your profile first; the report summarises your matches, gaps and learning plan."))
        if st.button("Build my profile", type="primary"):
            S.go("profile")
        return
    rec = e.recommend(p["skills"], p["education"], p["years"], limit=10)
    plan = e.plan(p["target"], p["skills"], p["education"], p["years"]) if p["target"] is not None else None
    md = _markdown(e, p, rec, plan)
    rows = [{"rank": i + 1, "role": r["name"], "match": round(r["match"], 1), "core_coverage": round(r["coverage"], 3),
             "postings": r["postings"], "confidence": r["confidence"]["label"],
             "matched_core_skills": "; ".join(m["name"] for m in r["matched"]),
             "missing_core_skills": "; ".join(m["name"] for m in r["missing"])} for i, r in enumerate(rec["results"])]
    payload = {"generated": date.today().isoformat(),
               "profile": {"skills": [e.s_names[s] for s in p["skills"]], "education": C.EDU[p["education"]] if p["education"] else None,
                           "years": p["years"]}, "matches": rec["results"], "plan": plan}
    c1, c2, c3, _ = st.columns([1, 1, 1, 2])
    c1.download_button("⬇ Report (Markdown)", md.encode(), "jobfit-report.md", "text/markdown", use_container_width=True, type="primary")
    c2.download_button("⬇ Matches (CSV)", pd.DataFrame(rows).to_csv(index=False).encode(), "jobfit-matches.csv", "text/csv",
                       use_container_width=True)
    c3.download_button("⬇ Everything (JSON)", json.dumps(payload, indent=2).encode(), "jobfit-report.json", "application/json",
                       use_container_width=True)
    if plan is None:
        st.caption("Tip: choose a target role in the Learning Plan to include it in the report.")
    with st.container(border=True):
        st.markdown(md)
