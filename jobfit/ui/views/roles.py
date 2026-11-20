import streamlit as st

from ...engine import learning_links
from .. import charts as G
from .. import components as C
from .. import state as S

LEVELS = ["Internship", "Entry", "Mid", "Senior", "Lead", "Manager", "Director+"]


def _role_buttons(e, ids, prefix, cols=4):
    ids = list(ids)
    for start in range(0, len(ids), cols):
        cs = st.columns(cols)
        for c, rid in zip(cs, ids[start:start + cols]):
            if c.button(f"{e.r_names[rid]}  ·  {C.compact(e.r_n[rid])}", key=S.key(prefix, rid), use_container_width=True):
                S.go("roles", role_id=rid)


def _skill_items(lst, has, n):
    return [{"label": s["name"], "value": s["prevalence"], "state": ("have" if s["have"] else "miss") if has else None,
             "tip": f"{s['name']}: in {C.pct(s['prevalence'])} of postings · "
                    + (f"{s['lift']:.1f}× more common than across all jobs" if s["lift"] >= 1.5 else "common across many jobs")}
            for s in lst[:n]]


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Explore", "compass") + '<div class="jf-title">Role explorer</div>'
           '<p class="jf-t2" style="margin:6px 0 14px">What employers really ask for — skills, credentials, education, experience '
           'and seniority — measured across real postings.</p>')
    opts = S.role_options(e.build_id)
    qr = st.query_params.get("role", "")
    if "role_id" not in st.session_state and qr.isdigit() and int(qr) < e.R:
        st.session_state["role_id"] = int(qr)  # shareable link: ?role=<id>
    current = st.session_state.get("role_id")
    rid = st.selectbox("Role", opts, index=opts.index(current) if current in opts else None,
                       format_func=lambda r: f"{e.r_names[r]}  ·  {e.r_n[r]:,} postings",
                       placeholder="Search a role — e.g. Data Analyst, Registered Nurse, Electrician…", label_visibility="collapsed")
    if rid is None:
        if p["saved"]:
            C.show(C.h("Saved roles", "star"))
            _role_buttons(e, p["saved"], "sv")
        if p["recent"]:
            C.show(C.h("Recently viewed", "clock"))
            _role_buttons(e, p["recent"][:8], "rc")
        C.show(C.h("Most in-demand roles", "chart", "by number of postings"))
        _role_buttons(e, [r for r in opts if e.r_eligible[r]][:24], "top")
        return
    if rid != current:
        st.session_state["role_id"] = rid
        st.session_state.pop("role_level", None)
    st.query_params["role"] = str(rid)
    S.remember_role(rid)

    lv_counts = e.level_n[rid]
    avail = [LEVELS[i] for i in range(len(LEVELS)) if lv_counts[i] >= 30]
    level = st.session_state.get("role_level")
    R = e.role_profile(rid, p["skills"], level if level in avail else None, p["education"], p["years"])
    has = R["fit"] is not None
    g = R["groups"]

    # ------------------------------------------------------------- header
    with st.container(border=True):
        h1, h2 = st.columns([2.2, 1])
        with h1:
            badges = C.conf_badge(R["confidence"])
            if R.get("employer_concentration", 0) >= 0.5:
                badges += C.badge(f"{C.pct(R['employer_concentration'])} from one employer", "warn",
                                  "Most postings for this exact title come from one employer, so the profile mostly reflects their template"
                                  + (" — not used in recommendations" if R["single_employer"] else ""), "building")
            if R["generic"]:
                badges += C.badge("Broad title", "warn", "Used across many fields; the profile mixes several kinds of jobs", "info")
            view = f" · showing <b>{R['level_view']}</b> ({R['level_postings']:,})" if R["level_view"] else ""
            C.show(C.eyebrow("Role profile", "briefcase") + f'<div class="jf-title">{C.esc(R["name"])}</div>'
                   f'<div class="jf-row" style="margin-top:8px"><span class="jf-muted">{C.icon("database", 14)} '
                   f'{R["postings"]:,} postings analyzed{view}</span>{badges}</div>')
            b = st.columns(3)
            if b[0].button("🧭 Learning plan", type="primary", use_container_width=True):
                S.go("plan", plan_role=rid)
            saved = rid in p["saved"]
            if b[1].button("★ Saved" if saved else "☆ Save role", use_container_width=True):
                S.toggle_saved(rid)
                st.rerun()
            if b[2].button("⚖ Compare", use_container_width=True):
                p["compare"] = list(dict.fromkeys([rid] + p["compare"]))[:4]
                S.go("compare")
        with h2:
            if has:
                C.show(f'<div class="jf-row" style="justify-content:flex-end;gap:18px">{C.gauge(R["fit"]["match"], 104)}'
                       f'<div style="width:150px"><div class="jf-tag">Core coverage</div><div style="font-size:24px;font-weight:720">'
                       f'{C.pct(R["fit"]["coverage"])}</div>{C.meter(R["fit"]["coverage"])}'
                       f'<div class="jf-muted" style="font-size:12px;margin-top:5px">of weighted core skills</div></div></div>')
            else:
                C.show(C.callout("Add your skills on <b>My Profile</b> to see your fit and gaps for this role.", "", "user"))
        if len(avail) > 1:
            choice = st.segmented_control("Seniority view", ["All levels"] + avail,
                                          default=level if level in avail else "All levels", key=S.key("lvl", rid))
            new_level = None if choice in (None, "All levels") else choice
            if new_level != level:
                st.session_state["role_level"] = new_level
                st.rerun()

    main, side = st.columns([1.65, 1], gap="medium")
    with main:
        with st.container(border=True):
            C.show(C.h("What employers ask for", "layers", "green = you have it · dashed = gap" if has else "share of postings listing each skill"),
                   C.bar_list(_skill_items(g["skills"], has, 20), show_state=has))
            if len(g["skills"]) > 20:
                with st.expander(f"Show all {len(g['skills'])} skills"):
                    C.show(C.bar_list(_skill_items(g["skills"][20:], has, 60), show_state=has, max_value=g["skills"][0]["prevalence"]))
        if has:
            with st.container(border=True):
                C.show(C.h("Your skill gap by area", "target", "share of the role's core demand"))
                st.plotly_chart(G.gap_radar(e.gap_by_category(rid, p["skills"]), R["name"]), use_container_width=True,
                                config=G.CONFIG, key="role_radar")
        ls = R["level_shift"]
        if ls:
            with st.container(border=True):
                C.show(C.h("How requirements change with seniority", "activity",
                           f"{ls['junior_postings']:,} entry/mid vs {ls['senior_postings']:,} senior+ postings"))
                c1, c2 = st.columns(2)
                row = lambda s, kind: (f'<div class="jf-li"><span class="t">{C.esc(s["name"])}</span><span class="jf-muted jf-num" '
                                       f'style="font-size:12px">{C.pct(s["junior"])} → {C.pct(s["senior"])}</span>'
                                       f'{C.badge(("+" if s["delta"] > 0 else "") + str(round(s["delta"] * 100)), kind)}</div>')
                c1.markdown('<div class="jf"><div class="jf-tag">More common in senior roles</div><div class="jf-list">'
                            + "".join(row(s, "good") for s in ls["rises"]) + "</div></div>", unsafe_allow_html=True)
                c2.markdown('<div class="jf"><div class="jf-tag">More common in junior roles</div><div class="jf-list">'
                            + ("".join(row(s, "") for s in ls["falls"]) or '<p class="jf-muted">No notable decreases.</p>')
                            + "</div></div>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1, st.container(border=True):
            C.show(C.h("Soft skills", "user"), C.bar_list(_skill_items(g["soft"], has, 8), show_state=has, compact_rows=True)
                   if g["soft"] else '<p class="jf-muted">Rarely listed for this role.</p>')
        with c2, st.container(border=True):
            C.show(C.h("Licenses & certifications", "shield"), C.bar_list(_skill_items(g["credential"], has, 8), show_state=has, compact_rows=True)
                   if g["credential"] else '<p class="jf-muted">No credential appears in ≥2% of postings.</p>')
        with st.container(border=True):
            C.show(C.h("Learning resources for the top skills", "book", "searches, not endorsements"))
            top_learn = [s for s in g["skills"] if not (has and s["have"])][:6]
            cols = st.columns(2)
            for i, s in enumerate(top_learn):
                with cols[i % 2]:
                    C.show(f'<div style="margin-bottom:12px"><b>{C.esc(s["name"])}</b> <span class="jf-muted" style="font-size:12px">'
                           f'in {C.pct(s["prevalence"])} of postings</span>{C.links(learning_links(s["name"]))}</div>')
        with st.container(border=True):
            C.show(C.h("Real postings", "file", "closest to your profile" if has else "sample from the index"))
            cols = st.columns(2)
            for i, ps in enumerate(R["postings_sample"]):
                sk = C.chips([C.chip(s["name"], "have" if has and s["have"] else "", small=True) for s in ps["skills"][:9]])
                link = (f'<a href="{C.esc(ps["link"])}" target="_blank" rel="noopener noreferrer" style="font-size:12px">'
                        f'{C.icon("external", 12)} Original posting (may have expired)</a>') if ps["link"].startswith("http") else ""
                badge = C.badge(str(round(ps["match"])), "accent", "Your calibrated match to this posting") if ps["match"] is not None else ""
                yrs = f" · {ps['years']}+ yrs" if ps["years"] else ""
                with cols[i % 2]:
                    C.show(f'<div class="jf-posting"><div class="jf-row jf-between" style="align-items:flex-start;flex-wrap:nowrap">'
                           f'<div style="min-width:0"><b>{C.esc(ps["title"])}</b><div class="co">{C.esc(ps["company"] or "Company not listed")} · '
                           f'{ps["level"]}{yrs}</div></div>{badge}</div>{sk}{link}</div>')

    with side:
        with st.container(border=True):
            C.show(C.h("Skill mix", "sparkles"), C.seg_bar([(c["category"], c["share"], None) for c in R["category_mix"]]))
        with st.container(border=True):
            C.show(C.h("Skill category distribution", "chart"))
            st.plotly_chart(G.category_bars(R["category_mix"]), use_container_width=True, config=G.CONFIG, key="role_cats")
        with st.container(border=True):
            C.show(C.h("Seniority of postings", "activity"), C.seg_bar([(l["level"], l["postings"], l["postings"]) for l in R["levels"]]))
        edu_stated = sum(x["postings"] for x in R["education"]["distribution"])
        req = R["requirements_fit"]
        with st.container(border=True):
            parts = [C.h("Education asked", "grad", f"{C.pct(edu_stated / R['postings'])} state one" if edu_stated else "")]
            parts.append(C.seg_bar([(x["level"], x["postings"], x["postings"]) for x in R["education"]["distribution"]])
                         if edu_stated else '<p class="jf-muted">Postings rarely state an education requirement.</p>')
            if req["education"] and req["education"].get("meets_share") is not None:
                ok = req["education"]["meets_share"] >= 0.6
                parts.append(C.callout(f"Your education meets <b>{C.pct(req['education']['meets_share'])}</b> of stated requirements.",
                                       "good" if ok else "warn", "check" if ok else "alert"))
            C.show(*parts)
        hist = R["experience"]["histogram"]
        exp_stated = sum(x["postings"] for x in hist) + R["experience"]["over_15"]
        with st.container(border=True):
            C.show(C.h("Experience asked", "clock", f"{C.pct(exp_stated / R['postings'])} state years" if exp_stated else ""))
            if exp_stated >= 5:
                st.plotly_chart(G.experience_hist(hist, p["years"]), use_container_width=True, config=G.CONFIG, key="role_exp")
                if req["experience"]:
                    st.caption(f"Median requirement: **{req['experience']['median_years']} years**"
                               + (" · green = within your experience" if p["years"] is not None else ""))
            else:
                C.show('<p class="jf-muted">Too few postings state a years requirement.</p>')
        if g["benefit"]:
            with st.container(border=True):
                C.show(C.h("Benefits commonly listed", "gift"), C.chips([C.chip(s["name"], meta=C.pct(s["prevalence"]), small=True) for s in g["benefit"][:10]]))
        if g["requirement"]:
            with st.container(border=True):
                C.show(C.h("Working conditions", "wrench"), C.chips([C.chip(s["name"], meta=C.pct(s["prevalence"]), small=True) for s in g["requirement"][:10]]))
        if R["companies"]:
            with st.container(border=True):
                C.show(C.h("Who posts these jobs", "building"), '<div class="jf-list">' + "".join(
                    f'<div class="jf-li"><span class="t">{C.esc(c["name"])}</span><span class="jf-muted jf-num">{c["postings"]:,}</span></div>'
                    for c in R["companies"][:8]) + "</div>")
        with st.container(border=True):
            C.show(C.h("Similar roles", "compass", "by skill profile"))
            for r in R["related_roles"]:
                if st.button(f"{r['name']}  ·  {round(r['similarity'] * 100)}% similar", key=S.key("rel", r["id"]), use_container_width=True):
                    S.go("roles", role_id=r["id"])
