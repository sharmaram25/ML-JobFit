import pandas as pd
import streamlit as st

from ...documents import DocumentError, read_document
from .. import components as C
from .. import state as S


def _parse(text: str, name: str):
    e = S.get_engine()
    r = e.parse_text(text)
    r["text"] = text
    r["filename"] = name
    S.profile()["parsed"] = r


def _sync_ms():
    S.profile()["skills"] = list(st.session_state["ms_skills"])


def _add_suggested(key: str):
    picked = st.session_state.get(key) or []
    for sid in picked:
        S.add_skill(int(sid))
    st.session_state[key] = []


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Step 1", "user") + '<div class="jf-title">Your profile</div>'
           '<p class="jf-t2" style="margin:6px 0 18px">Import your resume to detect skills automatically, then review and fine-tune. '
           'Nothing is added without your confirmation.</p>')

    left, right = st.columns([1, 1.15], gap="large")

    # ------------------------------------------------------------- resume import
    with left:
        with st.container(border=True):
            C.show(C.h("Import from resume", "file", "PDF · DOCX · TXT"))
            up = st.file_uploader("Resume", type=["pdf", "docx", "txt", "md"], label_visibility="collapsed")
            if up is not None and st.session_state.get("last_upload") != (up.name, up.size):
                st.session_state["last_upload"] = (up.name, up.size)
                try:
                    with st.spinner(f"Reading {up.name}…"):
                        _parse(read_document(up.name, up.getvalue()), up.name)
                except DocumentError as ex:
                    st.error(str(ex))
            with st.expander("…or paste text instead"):
                txt = st.text_area("Resume text", height=180, label_visibility="collapsed",
                                   placeholder="Paste your resume or a list of skills…")
                if st.button("Detect skills", disabled=len(txt.strip()) < 10):
                    _parse(txt, "Pasted text")
            st.caption("🔒 Processed in memory to detect skills — never written to disk or shared.")

        r = p.get("parsed")
        if r:
            ex = r["experience"]
            facts = [f"<b>{C.esc(r['filename'])}</b> · {r['words']:,} words · found <b>{len(r['skills'])}</b> skills"]
            if r["education"]["level"]:
                facts.append(f"{C.esc(r['education']['name'])} degree (“{C.esc(r['education']['evidence'])}”)")
            if ex["estimate"] is not None:
                how = "stated in resume" if ex["stated"] is not None else f"estimated from {ex['n_date_ranges']} date ranges — please confirm"
                facts.append(f"~{ex['estimate']} yrs experience ({how})")
            C.show(C.callout(" · ".join(facts), "good", "check"))
            with st.container(border=True):
                C.show(C.h("Review detected skills", "eye", "untick anything that's wrong"))
                owned = set(p["skills"])
                df = pd.DataFrame([{"Keep": True, "Skill": s["name"], "In profile": s["id"] in owned,
                                    "Mentions": s["mentions"], "Found in": s["snippet"], "_id": s["id"]} for s in r["skills"]])
                if df.empty:
                    st.info("No skills detected — try pasting a skills section, or add skills manually.")
                else:
                    edited = st.data_editor(
                        df, hide_index=True, use_container_width=True, height=min(420, 38 + 35 * len(df)),
                        column_order=["Keep", "Skill", "In profile", "Mentions", "Found in"],
                        disabled=["Skill", "In profile", "Mentions", "Found in"],
                        column_config={"Keep": st.column_config.CheckboxColumn(width="small"),
                                       "In profile": st.column_config.CheckboxColumn(width="small"),
                                       "Mentions": st.column_config.NumberColumn(width="small"),
                                       "Found in": st.column_config.TextColumn(width="large")},
                        key=f"review_{r['filename']}_{len(df)}")
                    picked = edited[edited["Keep"] & ~edited["In profile"]]
                    if st.button(f"Add {len(picked)} skills to my profile", type="primary", disabled=picked.empty):
                        for sid in picked["_id"]:
                            S.add_skill(int(sid))
                        if r["education"]["level"] and p["education"] is None:
                            p["education"] = r["education"]["level"]
                        if ex["estimate"] is not None and p["years"] is None:
                            p["years"] = float(ex["estimate"])
                        p["resume_text"], p["resume_name"] = r["text"], r["filename"]
                        p["parsed"] = None
                        S.toast(f"Added {len(picked)} skills")
                        st.rerun()

    # ------------------------------------------------------------- skills & background
    with right:
        with st.container(border=True):
            C.show(C.h("Skills", "layers", f"{len(p['skills'])} added" if p["skills"] else ""))
            opts = S.skill_options(e.build_id)
            extra = [s for s in p["skills"] if s not in set(opts)]
            st.session_state["ms_skills"] = list(p["skills"])
            st.multiselect("Your skills", options=extra + opts, key="ms_skills", on_change=_sync_ms,
                           format_func=lambda i: e.s_names[i], placeholder="Type to search 20,000 popular skills…",
                           label_visibility="collapsed")
            c1, c2 = st.columns([3, 1])
            free = c1.text_input("Add any skill", placeholder="Not in the list? Type any skill, abbreviation (JS, K8s, EHR)…",
                                 label_visibility="collapsed", key="free_skill")
            if c2.button("Add", use_container_width=True) and free.strip():
                res = e.resolve_many([free])
                if res["resolved"]:
                    s = res["resolved"][0]
                    S.add_skill(s["id"])
                    S.toast(f"Added {s['name']}" + ("" if s["match"] == "exact" else f" (matched “{free}”)"))
                    st.rerun()
                else:
                    sug = res["unknown"][0]["suggestions"]
                    st.warning(f"“{free}” isn't in the market vocabulary."
                               + (" Did you mean: " + ", ".join(x["name"] for x in sug) + "?" if sug else " Try a more common spelling."))
            st.caption(f"Matched against {C.compact(e.V)} canonical skills, including abbreviations and spelling variants.")

        with st.container(border=True):
            C.show(C.h("Background", "grad", "used to check education & experience requirements"))
            c1, c2 = st.columns(2)
            edu_opts = [None, 1, 2, 3, 4, 5]
            p["education"] = c1.selectbox("Highest education", edu_opts, index=edu_opts.index(p["education"]),
                                          format_func=lambda v: "Prefer not to say" if v is None else C.EDU[v])
            p["years"] = c2.number_input("Years of experience", min_value=0.0, max_value=60.0, step=0.5,
                                         value=p["years"], placeholder="e.g. 3")

        if p["skills"]:
            score: dict = {}
            owned = set(p["skills"])
            for sid in p["skills"][-5:]:
                for i, rel in enumerate(e.skill_profile(sid)["related"]):
                    if rel["id"] in owned or rel["type"] not in ("hard", "credential"):
                        continue
                    score[rel["id"]] = score.get(rel["id"], 0) + (20 - i) * (1 + rel["lift"]) ** 0.5
            top = sorted(score, key=lambda k: -score[k])[:14]
            if top:
                with st.container(border=True):
                    C.show(C.h("Often listed alongside your skills", "sparkles", "click to add"))
                    st.pills("Suggestions", top, selection_mode="multi", format_func=lambda i: f"+ {e.s_names[i]}",
                             key="sugg_pills", on_change=_add_suggested, args=("sugg_pills",), label_visibility="collapsed")

        b1, b2 = st.columns(2)
        if b1.button("🎯  See my career matches", type="primary", use_container_width=True, disabled=not p["skills"]):
            S.go("matches")
        if b2.button("Clear profile", use_container_width=True):
            S.reset()
            st.rerun()
