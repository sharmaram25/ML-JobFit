import streamlit as st

from .. import charts as G
from .. import components as C
from .. import state as S

TIER = {"core": ("Core", "good"), "important": ("Important", "accent"), "differentiator": ("Stand-out", "")}


def _lift(item: dict) -> str:
    return "{:.1f}×".format(max(b["lift"] for b in item["bridges"]))


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Step 3", "route") + '<div class="jf-title">Learning plan</div>'
           '<p class="jf-t2" style="margin:6px 0 14px">Pick a target role. Missing skills are ordered by how much each one closes '
           'your gap, with the skills you already have that make each one easier to learn.</p>')

    default = st.session_state.get("plan_role", p["target"])
    if default is None and S.has_profile():
        rec = e.recommend(p["skills"], p["education"], p["years"], limit=1)
        default = rec["results"][0]["id"] if rec["results"] else None
    opts = S.role_options(e.build_id)
    rid = st.selectbox("Target role", opts, index=opts.index(default) if default in opts else None,
                       format_func=lambda r: f"{e.r_names[r]}  ·  {e.r_n[r]:,} postings", placeholder="Choose a target role…")
    if rid is None:
        C.show(C.empty("route", "Choose a target role", "Pick any role above — or add your skills first so the plan starts from what you know."))
        return
    st.session_state["plan_role"] = rid
    p["target"] = rid
    if not S.has_profile():
        C.show(C.callout("You haven't added skills yet, so this plan starts from zero. Add your skills on <b>My Profile</b> for a personal plan.", "warn", "info"))

    P = e.plan(rid, p["skills"], p["education"], p["years"])
    items = [it for ph in P["phases"] for it in ph["items"]]
    with st.container(border=True):
        h1, h2 = st.columns([2, 1])
        with h1:
            msg = (f"Learning these <b>{len(items)}</b> skills in order raises your coverage of this role's core requirements from "
                   f"<b>{C.pct(P['start']['coverage'])}</b> to <b>{C.pct(P['end']['coverage'])}</b> (match {round(P['start']['match'])} → "
                   f"{round(P['end']['match'])}). Each step is picked for the largest combined gain."
                   if items else "You already cover this role's frequently requested skills — see the credentials and notes below.")
            C.show(C.eyebrow("Target role", "flag") + f'<div class="jf-title">{C.esc(P["role"]["name"])}</div>'
                   f'<div class="jf-row" style="margin-top:8px">{C.conf_badge(P["role"]["confidence"])}'
                   f'<span class="jf-muted">{P["role"]["postings"]:,} postings</span></div><p class="jf-t2" style="margin-top:12px">{msg}</p>')
        with h2:
            C.show(f'<div class="jf-row" style="justify-content:flex-end;gap:14px;flex-wrap:nowrap">'
                   f'{C.gauge(P["start"]["coverage"] * 100, 96, label="coverage")}<span class="jf-muted">{C.icon("route", 22)}</span>'
                   f'{C.gauge(P["end"]["coverage"] * 100, 96, label="after")}</div>')

    main, side = st.columns([1.65, 1], gap="medium")
    with main:
        if len(P["trajectory"]) > 1:
            with st.container(border=True):
                C.show(C.h("Progress as you learn", "activity", "hover to see each step"))
                st.plotly_chart(G.progress(P["trajectory"]), use_container_width=True, config=G.CONFIG)
                st.caption("Coverage = how much of what employers commonly ask for you'd have. Match is calibrated similarity and saturates sooner.")
        for n, ph in enumerate([ph for ph in P["phases"] if ph["items"]], 1):
            C.show(f'<div class="jf-phase"><span class="dot">{n}</span><div><b>{ph["name"]}</b>'
                   f'<div class="jf-muted" style="font-size:13px">{ph["description"]}</div></div></div>')
            for it in ph["items"]:
                label, kind = TIER[it["tier"]]
                bridges = (f'{C.icon("link", 13)} Builds on ' + ", ".join(
                    f'<b title="Listed together {b["together"]:,} times — {b["lift"]:.1f}× more often than chance">{C.esc(b["name"])}</b>'
                    for b in it["bridges"])) if it["bridges"] else '<span class="jf-muted">New area for you</span>'
                c1, c2 = st.columns([5, 1.1])
                with c1:
                    C.show(f'<div class="jf-step"><div class="jf-row"><b style="font-size:14.5px">{C.esc(it["name"])}</b>'
                           f'{C.badge(label, kind)}<span class="jf-muted" style="font-size:12.5px">in {C.pct(it["prevalence"])} of postings</span>'
                           f'<span class="gain" style="margin-left:auto" title="Core coverage after this step: {C.pct(it["coverage_after"])}">'
                           f'+{max(0, it["coverage_gain"]) * 100:.1f} pts</span></div>'
                           f'<div class="jf-why" style="margin-top:6px">{bridges}</div>{C.links(it["links"], 4)}</div>')
                with c2:
                    st.write("")
                    if st.button("✓ I have this", key=S.key("learn", it["id"]), use_container_width=True,
                                 help="Adds the skill to your profile and recalculates the plan"):
                        S.add_skill(it["id"])
                        S.toast(f"Added {it['name']} to your profile")
                        st.rerun()
    with side:
        if P["quick_wins"]:
            with st.container(border=True):
                C.show(C.h("Quick wins", "zap", "closest to what you know"), '<div class="jf-list">' + "".join(
                    f'<div class="jf-li"><span class="t"><b>{C.esc(q["name"])}</b><br><span class="jf-muted" style="font-size:12px">via '
                    f'{C.esc(", ".join(b["name"] for b in q["bridges"]))}</span></span>'
                    f'{C.badge(_lift(q), "good")}</div>' for q in P["quick_wins"]) + "</div>")
        if P["credentials"]:
            with st.container(border=True):
                C.show(C.h("Credentials to consider", "shield"), '<div class="jf-list">' + "".join(
                    f'<div class="jf-li"><span class="t">{C.esc(c["name"])}</span><span class="jf-muted jf-num">{C.pct(c["prevalence"])}</span></div>'
                    for c in P["credentials"]) + "</div>")
        for n in P["notes"]:
            C.show(C.callout(C.esc(n["text"]), "warn", "grad" if n["kind"] == "education" else "clock"))
        with st.container(border=True):
            C.show(C.h("How this plan is built", "info"),
                   '<ul class="jf-t2" style="font-size:13px;padding-left:18px;margin:0">'
                   "<li>Candidates are skills in ≥4% of this role's postings that you don't list.</li>"
                   "<li>Each step picks the skill with the largest combined gain in core coverage and similarity.</li>"
                   "<li><b>Builds on</b> = skills you have that co-occur with it far more than chance — usually a gentler learning curve.</li>"
                   "<li>Course links are searches, not endorsements.</li></ul>")
