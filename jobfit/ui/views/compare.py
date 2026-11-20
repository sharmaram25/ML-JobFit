import streamlit as st

from .. import components as C
from .. import state as S

COLORS = ["var(--viz-1)", "var(--viz-2)", "var(--viz-3)", "var(--viz-4)"]


def _cell(v: float, scale: float = 0.7) -> str:
    a = min(1.0, v / scale)
    return f"background:color-mix(in srgb, var(--viz-1) {round(a * 85)}%, transparent);color:{'#fff' if a > 0.55 else 'var(--text)'}"


def render():
    e = S.get_engine()
    p = S.profile()
    C.show(C.eyebrow("Explore", "columns") + '<div class="jf-title">Compare roles</div>'
           '<p class="jf-t2" style="margin:6px 0 14px">Up to four roles side by side: how often each skill is requested, how similar '
           'the roles are, and where your profile fits best.</p>')
    opts = S.role_options(e.build_id)
    default = [r for r in (p["compare"] or p["saved"][:3]) if r in set(opts)][:4]
    ids = st.multiselect("Roles", opts, default=default, max_selections=4, format_func=lambda r: f"{e.r_names[r]}  ·  {e.r_n[r]:,}",
                         placeholder="Add 2–4 roles, e.g. Data Analyst, Data Scientist, Data Engineer…", label_visibility="collapsed")
    p["compare"] = ids
    if not ids:
        C.show(C.empty("columns", "Choose roles to compare", "Add two to four roles above — for example Data Analyst, Data Scientist and Data Engineer."))
        return
    cmp = e.compare(ids, p["skills"])
    has = cmp["fit"] is not None
    cols = st.columns(max(2, len(ids)))
    for i, (col, r) in enumerate(zip(cols, cmp["roles"])):
        req = r["requirements"]
        fit = cmp["fit"][i] if has else None
        with col:
            C.show(C.card(
                f'<div style="height:3px;background:{COLORS[i]};border-radius:3px;margin:-8px 0 12px"></div>'
                f'<div class="jf-row jf-between" style="align-items:flex-start;flex-wrap:nowrap"><div style="min-width:0">'
                f'<div class="jf-name" style="font-size:16px">{C.esc(r["name"])}</div>'
                f'<div class="jf-muted" style="font-size:12.5px;margin:3px 0 8px">{r["postings"]:,} postings</div>{C.conf_badge(r["confidence"])}</div>'
                f'{C.gauge(fit["match"], 70, 7) if fit else ""}</div><div class="jf-divider"></div>'
                f'<div class="jf-li"><span class="t jf-muted">Typical education</span><b>{C.esc(req["education"]["typical"]) if req["education"] else "—"}</b></div>'
                f'<div class="jf-li"><span class="t jf-muted">Median experience asked</span><b>{str(req["experience"]["median_years"]) + " yrs" if req["experience"] else "—"}</b></div>'
                + (f'<div class="jf-li"><span class="t jf-muted">Your core coverage</span><b>{C.pct(fit["coverage"])}</b></div>' if fit else "")
                + (f'<div class="jf-muted" style="font-size:12px;margin-top:8px">e.g. {C.esc(", ".join(r["top_companies"]))}</div>' if r["top_companies"] else "")))

    head = "".join(f'<th style="text-align:center"><span style="display:inline-block;width:8px;height:8px;border-radius:2px;'
                   f'background:{COLORS[i]};margin-right:6px"></span>{C.esc(r["name"])}</th>' for i, r in enumerate(cmp["roles"]))
    rows = []
    for s in cmp["skills"]:
        you = (f'<td>{C.badge("Yes", "good", ic="check") if s["have"] else "<span class=jf-muted>—</span>"}</td>' if has else "")
        cells = "".join(f'<td class="cell"><div style="{_cell(v)}" title="{C.esc(s["name"])}: {C.pct(v)} of {C.esc(cmp["roles"][i]["name"])} postings">'
                        f'{C.pct(v) if v >= 0.01 else "·"}</div></td>' for i, v in enumerate(s["values"]))
        rows.append(f'<tr><td>{C.esc(s["name"])} <span class="jf-muted" style="font-size:11.5px">{C.esc(s["category"])}</span></td>{you}{cells}</tr>')
    C.show(C.card(C.h("Skill demand side by side", "layers", "share of each role's postings")
                  + f'<div style="overflow:auto"><table class="jf-table"><thead><tr><th>Skill</th>{"<th>You</th>" if has else ""}{head}</tr></thead>'
                  f'<tbody>{"".join(rows)}</tbody></table></div>'))
    if len(ids) > 1:
        body = "".join(f'<tr><td><b>{C.esc(r["name"])}</b></td>' + "".join(
            f'<td class="cell"><div style="{"opacity:.35;" if a == b else ""}{_cell(v, 1.0)}">{round(v * 100)}%</div></td>'
            for b, v in enumerate(cmp["similarity"][a])) + "</tr>" for a, r in enumerate(cmp["roles"]))
        C.show(C.card(C.h("How similar are these roles?", "compass", "cosine similarity of skill profiles")
                      + f'<div style="overflow:auto"><table class="jf-table"><thead><tr><th></th>'
                      + "".join(f'<th style="text-align:center">{C.esc(r["name"])}</th>' for r in cmp["roles"])
                      + f'</tr></thead><tbody>{body}</tbody></table></div><p class="jf-muted" style="font-size:12.5px;margin-top:8px">'
                      'Above ~60% the roles draw on largely the same skills — moving between them is usually easier.</p>'))
