import json

import pandas as pd
import streamlit as st

from .. import charts as G
from .. import components as C
from .. import state as S

METHODS = {
    "hybrid": "Fit + market evidence (hybrid)",
    "knn": "Nearest real postings (k-NN)",
    "similarity": "Profile similarity",
    "blend": "Blend: similarity + coverage",
    "coverage": "Core skill coverage",
}


def method_accuracy(card: dict, method: str):
    ev = card["evaluation"]
    if method in ("knn", "hybrid"):
        return ev.get(method, {}).get("six_skills")
    alpha = {"similarity": "1.0", "blend": "0.5", "coverage": "0.0"}[method]
    return ev["by_alpha"].get(alpha, {}).get("six_skills")


def match_card_html(r: dict, i: int, user_level) -> str:
    drivers = " · ".join(f"<b>{C.esc(d['name'])}</b> {C.pct(d['share'])}" for d in r["drivers"][:4]) or "General skills overlap"
    level = (f'<span title="Share of this role\'s postings at the {user_level} level (from your years of experience)">'
             f'{C.icon("activity", 13)} {C.pct(r["at_your_level_share"])} at {user_level} level</span>'
             if r.get("at_your_level_share") is not None else "")
    gaps = (f'<div class="jf-tag" style="margin-bottom:7px">Most valuable gaps</div>' + C.chips(
        [C.chip(m["name"], "miss", C.pct(m["prevalence"]), f"{m['name']}: in {C.pct(m['prevalence'])} of {r['name']} postings", True)
         for m in r["missing"][:6]])) if r["missing"] else C.callout("You have every core skill for this role.", "good", "check")
    return (
        f'<div style="display:grid;grid-template-columns:46px minmax(0,1fr) auto;gap:16px;align-items:start">'
        f'<div class="jf-rank {"top" if i == 0 else ""}">{i + 1}</div><div style="min-width:0">'
        f'<div class="jf-row"><span class="jf-name">{C.esc(r["name"])}</span>{C.conf_badge(r["confidence"])}</div>'
        f'<div class="jf-meta"><span>{C.icon("briefcase", 13)} {C.fmt(r["postings"])} postings</span>{level}{C.req_badges(r["requirements"])}</div>'
        f'<div class="jf-kv"><div><div class="k" title="Weighted share of the role\'s core skills (in ≥10% of postings) you have; lighter bar = after the top 3 gaps">'
        f'{C.icon("layers", 12)} Core coverage</div><div class="jf-row" style="flex-wrap:nowrap"><div style="flex:1">'
        f'{C.meter(r["coverage"], r["coverage_after_3"])}</div><b class="jf-num">{C.pct(r["coverage"])}</b></div>'
        f'<div class="jf-muted" style="font-size:12px;margin-top:4px">{r["core_have"]} of {r["core_total"]} core skills · {C.pct(r["coverage_after_3"])} with 3 more</div></div>'
        f'<div style="grid-column:span 2"><div class="k">{C.icon("zap", 12)} Why it matches</div><div class="jf-why">{drivers}</div></div></div>'
        f'{gaps}</div><div title="Calibrated match: your skill mix is closer to this role than {round(r["match"])}% of real postings are to their own role">'
        f'{C.gauge(r["match"], 96)}</div></div>')


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Step 2", "target") + '<div class="jf-title">Career matches</div>')
    if not S.has_profile():
        C.show(C.empty("target", "Add your skills to see matches",
                       "Import a resume or type a few skills. Matches appear instantly and every score comes with its evidence."))
        if st.button("Build my profile", type="primary"):
            S.go("profile")
        return

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.5, 1.3, 1.4, 0.9])
        order = sorted(METHODS, key=lambda m: -e.method_scores.get(m, 0))
        if "method" not in st.session_state:
            st.session_state["method"] = e.best_method
        method = c1.selectbox("Ranking method", order, key="method",
                              format_func=lambda m: ("★ " if m == e.best_method else "") + METHODS[m],
                              help="All methods were evaluated on 20,000 held-out postings; see Method & Accuracy.")
        cats = sorted({c for c in e.s_cats if c not in ("Other", "Benefits", "Education", "Experience", "Working Conditions", "Soft Skills", "Credentials")})
        field = c2.selectbox("Field", ["All fields"] + cats, key="field")
        conf = c3.segmented_control("Data confidence", ["All", "Medium+", "High"], default="All", key="conf") or "All"
        broad = c4.toggle("Broad titles", key="broad", help="Include broad titles such as “Manager” or “Analyst”.")
        acc = method_accuracy(e.card, method)
        if acc:
            how = {"knn": "Ranked by a similarity-weighted vote of the 150 real postings most like your profile — favours "
                          "high-volume roles even when your fit is weaker. ",
                   "hybrid": "Ranked by profile similarity, boosted for roles that the 150 most similar real postings belong to. ",
                   "similarity": "Ranked by cosine similarity between your skills and each role's profile. ",
                   "blend": "Ranked by an equal mix of similarity and core-skill coverage. ",
                   "coverage": "Ranked by the share of each role's core skills you have. "}[method]
            st.caption(f"{how}Held-out accuracy with 6 skills: right role in the top 5 **{C.pct(acc['top5'])}** of the time, "
                       f"top 1 {C.pct(acc['top1'])}.")

    limit = st.session_state.get("match_limit", 12)
    rec = e.recommend(p["skills"], p["education"], p["years"], limit=limit, include_generic=broad,
                      min_postings={"All": 0, "Medium+": 150, "High": 500}[conf],
                      category=None if field == "All fields" else field, method=method)
    R = rec["results"]
    ign = f" ({len(rec['ignored_skills'])} items such as degrees are checked separately)" if rec["ignored_skills"] else ""
    st.caption(f"Based on {len(rec['used_skills'])} of your skills{ign}. Match = your similarity to each role, "
               f"calibrated against {C.compact(e.n_postings)} real postings.")
    if not R:
        C.show(C.empty("target", "No matches with these filters", "Try another field, include broad titles, or lower the confidence filter."))
        return

    top = R[0]
    left, right = st.columns([1.6, 1], gap="medium")
    with left:
        with st.container(border=True):
            C.show(C.h("Opportunity map", "activity", "match vs. market size · bubble = coverage"))
            st.plotly_chart(G.opportunity_map(R), use_container_width=True, config=G.CONFIG)
    with right:
        with st.container(border=True):
            C.show(f'<div class="jf-tag">Best match</div><div class="jf-row jf-between" style="align-items:flex-start;margin-top:4px">'
                   f'<div style="min-width:0"><div class="jf-title" style="font-size:22px">{C.esc(top["name"])}</div>'
                   f'<div class="jf-muted" style="font-size:12.5px;margin-top:4px">{C.fmt(top["postings"])} postings · '
                   f'{top["core_have"]}/{top["core_total"]} core skills</div></div>{C.gauge(top["match"], 88)}</div>'
                   f'<div class="jf-divider"></div><div class="jf-tag" style="margin-bottom:8px">Learn next for the biggest gain</div>'
                   + C.chips([C.chip(m["name"], "miss", small=True) for m in top["missing"][:4]]))
            if st.button("🧭  Build my learning plan", type="primary", use_container_width=True):
                S.go("plan", plan_role=top["id"])
            C.show(C.callout("Scores reflect skill overlap with real postings — not salary, location or hiring odds.", "", "info"))

    for i, r in enumerate(R):
        with st.container(border=True):
            C.show(match_card_html(r, i, rec.get("user_level")))
            b = st.columns([1, 1, 1, 3])
            if b[0].button("Explore role", key=S.key("mx", r["id"]), use_container_width=True):
                S.go("roles", role_id=r["id"])
            if b[1].button("Learning plan", key=S.key("mp", r["id"]), use_container_width=True):
                S.go("plan", plan_role=r["id"])
            saved = r["id"] in p["saved"]
            if b[2].button("★ Saved" if saved else "☆ Save", key=S.key("ms", r["id"]), use_container_width=True):
                S.toggle_saved(r["id"])
                st.rerun()
            with st.expander("Skill-gap radar & matched skills"):
                g1, g2 = st.columns([1.2, 1])
                with g1:
                    st.plotly_chart(G.gap_radar(e.gap_by_category(r["id"], p["skills"]), r["name"]),
                                    use_container_width=True, config=G.CONFIG, key=S.key("radar", r["id"]))
                with g2:
                    C.show(C.h("Core skills you have", "check"),
                           C.chips([C.chip(m["name"], "have", C.pct(m["prevalence"]), small=True) for m in r["matched"]])
                           if r["matched"] else '<p class="jf-muted">None yet.</p>')

    c1, c2, c3 = st.columns([1, 1, 2])
    if limit < 48 and len(R) >= limit and c1.button("Show more roles", use_container_width=True):
        st.session_state["match_limit"] = limit + 12
        st.rerun()
    rows = [{"rank": i + 1, "role": r["name"], "match": round(r["match"], 1), "core_coverage": round(r["coverage"], 3),
             "postings": r["postings"], "confidence": r["confidence"]["label"],
             "matched_core_skills": "; ".join(m["name"] for m in r["matched"]),
             "missing_core_skills": "; ".join(m["name"] for m in r["missing"])} for i, r in enumerate(R)]
    c2.download_button("⬇ Download CSV", pd.DataFrame(rows).to_csv(index=False).encode(), "jobfit_matches.csv",
                       "text/csv", use_container_width=True)
    c3.download_button("⬇ Download JSON", json.dumps({"method": method, "matches": R}, indent=2).encode(),
                       "jobfit_matches.json", "application/json")
