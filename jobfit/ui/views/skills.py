import streamlit as st

from .. import components as C
from .. import state as S

TYPE_LABEL = {"hard": "Technical / domain skill", "soft": "Soft skill", "credential": "License / certification",
              "education": "Education", "benefit": "Benefit", "requirement": "Working condition"}


@st.cache_data(show_spinner=False)
def _all_skill_options(_build_id: str) -> list[int]:
    e = S.get_engine()
    return list(range(min(e.V, 40000)))


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Explore", "layers") + '<div class="jf-title">Skill explorer</div>'
           '<p class="jf-t2" style="margin:6px 0 14px">How in-demand is a skill, which roles rely on it most, and what it is usually paired with.</p>')
    opts = _all_skill_options(e.build_id)
    qs = st.query_params.get("skill", "")
    if "skill_id" not in st.session_state and qs.isdigit() and int(qs) < e.V:
        st.session_state["skill_id"] = int(qs)  # shareable link: ?skill=<id>
    cur = st.session_state.get("skill_id")
    if cur is not None and cur not in opts:
        opts = [cur] + opts
    sid = st.selectbox("Skill", opts, index=opts.index(cur) if cur in opts else None,
                       format_func=lambda i: f"{e.s_names[i]}  ·  {e.s_df[i]:,} postings",
                       placeholder="Search a skill — e.g. Python, Phlebotomy, Forklift, GAAP…", label_visibility="collapsed")
    if sid is None:
        ins = e.insights()
        tabs = st.tabs(["Technical & domain", "Soft skills", "Credentials"])
        for tab, k in zip(tabs, ["top_hard", "top_soft", "top_credentials"]):
            with tab, st.container(border=True):
                items = ins[k]
                C.show(C.bar_list([{"label": s["name"], "value": s["share"], "right": C.compact(s["postings"]),
                                    "tip": f"{s['name']}: in {C.pct(s['share'], 1)} of all postings"} for s in items]))
                pick = st.selectbox("Open a skill", [None] + [s["id"] for s in items], key=S.key("open", k),
                                    format_func=lambda i: "Open a skill…" if i is None else e.s_names[i])
                if pick is not None:
                    st.session_state["skill_id"] = pick
                    st.rerun()
        return
    st.session_state["skill_id"] = sid
    st.query_params["skill"] = str(sid)
    sp = e.skill_profile(sid, p["skills"])
    owned = sid in p["skills"]
    can_add = sp["type"] in ("hard", "soft", "credential")

    with st.container(border=True):
        h1, h2 = st.columns([3, 1])
        with h1:
            aliases = (f'<span class="jf-muted" style="font-size:12.5px">Also matched as: {C.esc(", ".join(sp["aliases"][:6]))}</span>'
                       if sp["aliases"] else "")
            C.show(C.eyebrow(TYPE_LABEL.get(sp["type"], "Skill"), "layers") + f'<div class="jf-title">{C.esc(sp["name"])}</div>'
                   f'<div class="jf-row" style="margin-top:8px">{C.badge(sp["category"])}{aliases}</div>')
        with h2:
            if can_add:
                if st.button("✓ In your profile" if owned else "＋ Add to my profile", type="secondary" if owned else "primary",
                             disabled=owned, use_container_width=True):
                    S.add_skill(sid)
                    S.toast(f"Added {sp['name']} to your profile")
                    st.rerun()
    cols = st.columns(4)
    top_role = sp["top_roles_by_volume"][0] if sp["top_roles_by_volume"] else None
    tiles = [("Postings listing it", f"{sp['postings']:,}", f"{C.pct(sp['share'], 2)} of all postings", "database"),
             ("Popularity rank", f"#{sp['rank']:,}", f"of {C.compact(e.V)} skills", "chart"),
             ("Top role", top_role["name"] if top_role else "—", f"{top_role['count']:,} postings" if top_role else "", "briefcase"),
             ("Related skills", str(len(sp["related"])), "strong co-occurrence", "link")]
    for c, t in zip(cols, tiles):
        with c:
            C.show(C.stat(*t))

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        C.show(C.h("Roles that ask for it most", "briefcase", "by number of postings"),
               C.bar_list([{"label": r["name"], "value": r["count"], "right": C.compact(r["count"]),
                            "tip": f"{r['name']}: {r['count']:,} postings ({C.pct(r['prevalence'])} of the role)"}
                           for r in sp["top_roles_by_volume"][:10]], fmt_value=C.compact))
    with c2, st.container(border=True):
        C.show(C.h("Roles where it is most essential", "target", "share of the role's postings"),
               C.bar_list([{"label": r["name"], "value": r["prevalence"], "tip": f"Listed in {C.pct(r['prevalence'])} of {r['name']} postings"}
                           for r in sp["top_roles_by_share"][:10]], max_value=1))
    roles_here = list(dict.fromkeys([r["id"] for r in sp["top_roles_by_volume"][:10] + sp["top_roles_by_share"][:10]]))
    if roles_here:
        pick = st.selectbox("Open one of these roles", [None] + roles_here, format_func=lambda r: "Open one of these roles…" if r is None else e.r_names[r])
        if pick is not None:
            S.go("roles", role_id=pick)

    c1, c2 = st.columns([1.6, 1])
    with c1, st.container(border=True):
        has = S.has_profile()
        C.show(C.h("Usually paired with", "link", f"share of {sp['name']} postings that also list it"),
               C.bar_list([{"label": r["name"], "value": r["p_given"], "state": ("have" if r["have"] else "none") if has else None,
                            "tip": f"{C.pct(r['p_given'])} of postings with {sp['name']} also list {r['name']} ({r['lift']:.1f}× chance)"}
                           for r in sp["related"][:15]], max_value=1, show_state=has))
        rel = [r["id"] for r in sp["related"][:15]]
        if rel:
            pick = st.selectbox("Open a related skill", [None] + rel, format_func=lambda i: "Open a related skill…" if i is None else e.s_names[i])
            if pick is not None:
                st.session_state["skill_id"] = pick
                st.rerun()
    with c2, st.container(border=True):
        C.show(C.h("Learn it", "book"), '<p class="jf-t2" style="font-size:13px">Search these platforms for courses and tutorials. '
               'Links are searches, not endorsements.</p>' + C.links(sp["links"]))
