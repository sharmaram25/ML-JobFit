import pandas as pd
import streamlit as st

from .. import components as C
from .. import state as S


def _share(items):
    return [{"label": s["name"], "value": s["share"], "right": C.pct(s["share"], 1), "tip": f"{s['name']}: {s['postings']:,} postings"}
            for s in items]


def render():
    e = S.get_engine()
    I = e.insights()
    T = I["totals"]
    C.show(C.eyebrow("Market", "chart") + '<div class="jf-title">Market insights</div>'
           f'<p class="jf-t2" style="margin:6px 0 14px">A bird\'s-eye view of what {C.compact(T["postings"])} postings ask for. '
           'Shares are the fraction of all postings listing each item.</p>')
    cols = st.columns(4)
    for c, t in zip(cols, [("Postings", C.compact(T["postings"]), "in the index", "database"),
                           ("Roles", f"{T['roles']:,}", "50+ postings each", "briefcase"),
                           ("Skills", C.compact(T["skills"]), "canonical, deduplicated", "layers"),
                           ("Employers", C.compact(T["companies"]), "distinct names", "building")]):
        with c:
            C.show(C.stat(*t))

    a, b = st.columns([1.6, 1])
    with a:
        C.show(C.card(C.h("Most requested technical & domain skills", "layers") + C.bar_list(_share(I["top_hard"]))))
    with b:
        C.show(C.card(C.h("Demand by skill area", "sparkles", "share of skill mentions")
                      + C.bar_list([{"label": c["category"], "value": c["share"]} for c in I["categories"][:12]], compact_rows=True)),
               C.card(C.h("Most requested soft skills", "user") + C.bar_list(_share(I["top_soft"][:8]), compact_rows=True)))
    a, b = st.columns(2)
    edu = I["education"]
    stated = sum(x["postings"] for x in edu[1:])
    total = sum(x["postings"] for x in edu) or 1
    with a:
        C.show(C.card(C.h("Seniority of postings", "activity", "derived from titles")
                      + C.seg_bar([(l["level"], l["postings"], l["postings"]) for l in I["levels"]])))
    with b:
        C.show(C.card(C.h("Education requirements", "grad", f"{C.pct(stated / total)} of postings state one")
                      + C.seg_bar([(x["level"], x["postings"], x["postings"]) for x in edu[1:]])))
    a, b, c = st.columns(3)
    with a:
        C.show(C.card(C.h("Top licenses & certifications", "shield") + C.bar_list(_share(I["top_credentials"][:10]), compact_rows=True)))
    with b:
        C.show(C.card(C.h("Most listed benefits", "gift") + C.bar_list(_share(I["top_benefits"][:10]), compact_rows=True)))
    with c:
        C.show(C.card(C.h("Common working conditions", "wrench") + C.bar_list(_share(I["top_requirements"][:10]), compact_rows=True)))
    a, b = st.columns([1.6, 1])
    with a:
        rows = "".join(
            '<tr><td>{}</td><td>{}</td><td class="n">{}</td><td class="n">{}</td></tr>'.format(
                C.esc(s["role"]["name"]), C.esc(s["skill"]["name"]), C.pct(s["prevalence"]),
                "100×+" if s["lift"] >= 100 else "{:.0f}×".format(s["lift"]))
            for s in I["signature"])
        C.show(C.card(C.h("Signature skills of the biggest roles", "star", "most distinctive skill (≥15% of postings) by lift")
                      + '<table class="jf-table"><thead><tr><th>Role</th><th>Signature skill</th><th class="n">In postings</th>'
                      f'<th class="n">vs. all jobs</th></tr></thead><tbody>{rows}</tbody></table>'))
    with b:
        C.show(C.card(C.h("Most in-demand roles", "briefcase") + C.bar_list(
            [{"label": r["name"], "value": r["postings"], "right": C.compact(r["postings"])} for r in I["top_roles"][:10]],
            compact_rows=True, fmt_value=C.compact)),
               C.card(C.h("Most active employers", "building", "job boards excluded") + C.bar_list(
                   [{"label": x["name"], "value": x["postings"], "right": C.compact(x["postings"])} for x in I["top_companies"][:10]],
                   compact_rows=True, fmt_value=C.compact)))
    with st.container(border=True):
        C.show(C.h("Dataset snapshot", "database", "random sample of postings in the index"))
        st.dataframe(pd.DataFrame(e.sample_postings(12)).rename(columns=str.capitalize), hide_index=True, use_container_width=True)
