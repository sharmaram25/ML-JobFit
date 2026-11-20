import streamlit as st

from .. import components as C
from .. import state as S

EXAMPLE = """Data Analyst — Customer Insights

About the role
You will turn customer and sales data into insights that drive product and marketing decisions.

Responsibilities
- Build and maintain dashboards in Tableau or Power BI
- Write complex SQL queries against our data warehouse
- Partner with stakeholders to define KPIs and run A/B tests
- Present findings clearly to non-technical audiences

Requirements
- Bachelor's degree in Statistics, Economics, Computer Science or related field
- 2+ years of experience in data analysis
- Strong SQL and Excel skills
- Experience with Python or R for statistical analysis
- Excellent communication and problem-solving skills

Nice to have
- Experience with dbt, Snowflake or BigQuery
- Familiarity with machine learning concepts
- Google Analytics"""


def _list(items, has):
    if not items:
        return '<p class="jf-muted">None detected.</p>'
    rows = []
    for x in items:
        wording = (f' <span class="jf-muted" style="font-size:12px">“{C.esc(x["jd_wording"])}”</span>'
                   if x["jd_wording"].lower() != x["name"].lower() else "")
        state = C.badge("You have it", "good") if has and x["have"] else C.badge("Gap", "warn") if has else ""
        col = "var(--good)" if x["have"] else "var(--warn)"
        rows.append(f'<div class="jf-li" title="{C.esc(x["snippet"])}"><span style="color:{col}">'
                    f'{C.icon("check" if x["have"] else "plus", 15)}</span><span class="t">{C.esc(x["name"])}{wording}</span>{state}</div>')
    return '<div class="jf-list">' + "".join(rows) + "</div>"


def _load_example():
    st.session_state["jd_text"] = EXAMPLE


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Apply smarter", "file") + '<div class="jf-title">Job description match</div>'
           '<p class="jf-t2" style="margin:6px 0 14px">Paste a job ad. JobFit extracts required and preferred skills, checks them against '
           'your profile, identifies the role it resembles, and flags what is usually expected but unstated.</p>')
    left, right = st.columns([1, 1.35], gap="medium")
    with left, st.container(border=True):
        C.show(C.h("Job description", "edit"))
        st.button("✨ Try an example", on_click=_load_example)
        text = st.text_area("Job description", key="jd_text", height=380, label_visibility="collapsed",
                            placeholder="Paste the full job description here…")
        use_resume = False
        if p.get("resume_text"):
            use_resume = st.checkbox(f"Also check keywords against my resume text ({p.get('resume_name') or 'resume'})", value=True)
        go = st.button("Analyze match", type="primary", use_container_width=True, disabled=len(text.strip()) < 40)
        if not S.has_profile():
            st.caption("No profile yet — you'll still get the full breakdown of the ad.")
    if go:
        st.session_state["jd_result"] = e.jd_match(text, p["skills"], p["resume_text"] if use_resume else None)
    r = st.session_state.get("jd_result")
    with right:
        if not r:
            C.show(C.empty("file", "Your analysis appears here",
                           "Required vs. preferred skills, your coverage, the closest role in the market and requirement checks."))
            return
        has = S.has_profile()
        req = r["requirements"]
        edu_ok = (p["education"] >= req["education"]["level"]) if req["education"]["level"] and p["education"] else None
        yrs_ok = (p["years"] >= req["years"]) if req["years"] and p["years"] is not None else None
        edu_txt = (f'{C.esc(req["education"]["name"])} <span class="jf-muted">(“{C.esc(req["education"]["evidence"])}”)</span>'
                   if req["education"]["level"] else "not stated")
        edu_txt += " — above your level" if edu_ok is False else " — you meet it" if edu_ok else ""
        yrs_txt = (f"{req['years']}+ years" if req["years"] else "not stated")
        yrs_txt += f" — you have {p['years']:g}" if yrs_ok is False else " — you meet it" if yrs_ok else ""
        badges = (C.badge(f"{r['n_skills_found']} skills found", "accent") + C.badge(f"{len(r['required'])} required")
                  + C.badge(f"{len(r['preferred'])} preferred"))
        if has and r["required_coverage"] is not None:
            badges += C.badge(f"You have {C.pct(r['required_coverage'])} of required", "good" if r["required_coverage"] >= 0.7 else "warn")
        gauge = C.gauge(r["score"] * 100, 108, label="jd match") if has else ""
        C.show(C.card(f'<div class="jf-row" style="gap:20px;flex-wrap:nowrap">{gauge}<div style="flex:1"><div class="jf-row">{badges}</div>'
                      f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px">'
                      f'{C.callout("<b>Education:</b> " + edu_txt, "warn" if edu_ok is False else "good" if edu_ok else "", "grad")}'
                      f'{C.callout("<b>Experience:</b> " + yrs_txt, "warn" if yrs_ok is False else "good" if yrs_ok else "", "clock")}'
                      f'</div></div></div>'))
        if r["inferred_roles"]:
            role = r["inferred_roles"][0]
            with st.container(border=True):
                others = " · ".join(x["name"] for x in r["inferred_roles"][1:])
                C.show(f'<div class="jf-tag">This job looks most like</div><div class="jf-name" style="font-size:19px;margin:3px 0 6px">'
                       f'{C.esc(role["name"])}</div><div class="jf-row">{C.conf_badge(role["confidence"])}'
                       f'<span class="jf-muted" style="font-size:12.5px">{C.esc(others)}</span></div>')
                b1, b2, _ = st.columns([1, 1, 1.5])
                if b1.button("Role profile", use_container_width=True):
                    S.go("roles", role_id=role["id"])
                if b2.button("Plan for it", type="primary", use_container_width=True):
                    S.go("plan", plan_role=role["id"])
        c1, c2 = st.columns(2)
        with c1, st.container(border=True):
            C.show(C.h("Required", "flag", f"{sum(x['have'] for x in r['required'])}/{len(r['required'])} covered"), _list(r["required"], has))
        with c2, st.container(border=True):
            C.show(C.h("Preferred / nice to have", "star", f"{sum(x['have'] for x in r['preferred'])}/{len(r['preferred'])}"), _list(r["preferred"], has))
        if r["keywords_missing_from_resume"]:
            words = ", ".join(f"<b>{C.esc(x['jd_wording'])}</b>" for x in r["keywords_missing_from_resume"])
            C.show(C.callout("<b>Resume keyword check:</b> these skills are in your profile but not in your resume text. Applicant "
                             f"tracking systems often match exact wording — consider adding: {words}", "warn", "alert"))
        if r["typical_not_in_jd"] and r["inferred_roles"]:
            rn = r["inferred_roles"][0]["name"]
            with st.container(border=True):
                C.show(C.h("Usually expected for this role, but not in the ad", "eye", "good to prepare for interviews"),
                       C.chips([C.chip(x["name"], ("have" if x["have"] else "miss") if has else "", C.pct(x["prevalence"]),
                                       f"{x['name']}: in {C.pct(x['prevalence'])} of {rn} postings", True) for x in r["typical_not_in_jd"]]))
