"""HTML building blocks rendered with st.markdown. Every helper returns a single-line string
(Markdown would otherwise turn indented lines into code blocks) and escapes all data."""

from __future__ import annotations

from html import escape
from typing import Iterable, Optional

import streamlit as st

EDU = ["None stated", "High school", "Associate", "Bachelor's", "Master's", "Doctorate"]


def esc(x) -> str:
    return escape(str(x), quote=True)


def show(*parts: str) -> None:
    st.markdown('<div class="jf">' + "".join(parts) + "</div>", unsafe_allow_html=True)


# ------------------------------------------------------------------ formatting
def fmt(n) -> str:
    return "—" if n is None else f"{round(n):,}"


def compact(n) -> str:
    if n is None:
        return "—"
    if n >= 1e6:
        return f"{n / 1e6:.1f}".rstrip("0").rstrip(".") + "M"
    if n >= 1e4:
        return f"{round(n / 1e3)}K"
    if n >= 1e3:
        return f"{n / 1e3:.1f}".rstrip("0").rstrip(".") + "K"
    return str(round(n))


def pct(x, d: int = 0) -> str:
    if x is None:
        return "—"
    v = x * 100
    if 0 < v < 1 and d == 0:
        return "<1%"
    return f"{v:.{d}f}%"


# ------------------------------------------------------------------ icons
_P = {
    "home": '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V9.5"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "route": '<circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M8.5 19H16a3.5 3.5 0 0 0 0-7H8a3.5 3.5 0 0 1 0-7h7.5"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "compass": '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "columns": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M15 4v16"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "shield": '<path d="M12 3 4 6v6c0 5 3.4 8.4 8 9 4.6-.6 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    "alert": '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "sparkles": '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/>',
    "briefcase": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 13h18"/>',
    "database": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "grad": '<path d="m12 4 10 5-10 5L2 9z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/>',
    "activity": '<path d="M3 12h4l3 8 4-16 3 8h4"/>',
    "zap": '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "book": '<path d="M4 4h6a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4z"/><path d="M20 4h-6a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h7z"/>',
    "external": '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "building": '<rect x="4" y="3" width="16" height="18" rx="1.5"/><path d="M9 7h.01M15 7h.01M9 11h.01M15 11h.01M9 15h.01M15 15h.01M10 21v-3h4v3"/>',
    "gift": '<rect x="3" y="8" width="18" height="5" rx="1"/><path d="M5 13v8h14v-8M12 8v13"/>',
    "wrench": '<path d="M14.5 6.5a4 4 0 0 0 5 5L21 13l-8 8-3-3 8-8-1.5-1.5a4 4 0 0 1-5-5L9 6l3 3 2.5-2.5z"/>',
    "star": '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
    "flag": '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>', "down": '<path d="M12 5v14M6 13l6-6 6 6" transform="rotate(180 12 12)"/>',
    "cpu": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "edit": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m14 6 4 4"/>',
}


def icon(name: str, size: int = 16) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_P.get(name, "")}</svg>')


LOGO = ('<svg viewBox="0 0 32 32" width="34" height="34"><defs><linearGradient id="jfbm" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#5b8cff"/><stop offset="1" stop-color="#22d3ee"/></linearGradient></defs>'
        '<rect width="32" height="32" rx="9" fill="url(#jfbm)"/><path d="M9 17.5l4.5 4.5L23 10.5" stroke="#fff" '
        'stroke-width="3.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>')


# ------------------------------------------------------------------ building blocks
def card(inner: str, cls: str = "") -> str:
    return f'<div class="jf-card {cls}">{inner}</div>'


def h(title: str, ic: str = "", hint: str = "") -> str:
    return (f'<div class="jf-h">{icon(ic, 17) if ic else ""}{esc(title)}'
            f'{f"<span class=hint>{esc(hint)}</span>" if hint else ""}</div>')


def eyebrow(text: str, ic: str = "") -> str:
    return f'<div class="jf-eyebrow">{icon(ic, 14) if ic else ""}{esc(text)}</div>'


def badge(text: str, kind: str = "", tip: str = "", ic: str = "") -> str:
    t = f' title="{esc(tip)}"' if tip else ""
    return f'<span class="jf-badge {kind}"{t}>{icon(ic, 12) if ic else ""}{esc(text)}</span>'


def conf_badge(c: Optional[dict]) -> str:
    if not c:
        return ""
    return badge(c["label"], c["level"], f"{c['label']}: based on {fmt(c['n'])} postings",
                 "alert" if c["level"] == "low" else "shield")


def chip(name: str, state: str = "", meta: Optional[str] = None, tip: str = "", small: bool = False) -> str:
    ic = icon("check", 12) if state == "have" else icon("plus", 12) if state == "miss" else ""
    m = f'<span class="meta">{esc(meta)}</span>' if meta else ""
    t = f' title="{esc(tip)}"' if tip else ""
    return f'<span class="jf-chip {state} {"sm" if small else ""}"{t}>{ic}<span>{esc(name)}</span>{m}</span>'


def chips(items: Iterable[str]) -> str:
    return '<div class="jf-chips">' + "".join(items) + "</div>"


def gauge(value: float, size: int = 92, stroke: int = 9, label: str = "match") -> str:
    v = max(0.0, min(100.0, float(value or 0)))
    r = (size - stroke) / 2
    c = 2 * 3.14159265 * r
    off = c * (1 - v / 100)
    fs = round(size * 0.29)
    gid = f"jfg{size}{int(v * 10)}"
    lab = f"<small>{esc(label)}</small>" if label else ""
    return (f'<div class="jf-gauge" style="width:{size}px;height:{size}px" title="{esc(label)} {round(v)} / 100">'
            f'<svg width="{size}" height="{size}"><defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="var(--accent)"/><stop offset="1" stop-color="var(--accent-2)"/></linearGradient></defs>'
            f'<circle class="track" cx="{size / 2}" cy="{size / 2}" r="{r}" fill="none" stroke-width="{stroke}"/>'
            f'<circle class="bar" cx="{size / 2}" cy="{size / 2}" r="{r}" fill="none" stroke="url(#{gid})" stroke-width="{stroke}" '
            f'stroke-linecap="round" stroke-dasharray="{c:.2f}" stroke-dashoffset="{off:.2f}" style="--c:{c:.2f}"/></svg>'
            f'<div class="center"><div><b style="font-size:{fs}px">{round(v)}</b>{lab}</div></div></div>')


def meter(value: float, ghost: Optional[float] = None) -> str:
    w = max(0.0, min(1.0, value or 0)) * 100
    g = f'<i class="ghost" style="width:{min(100, (ghost or 0) * 100):.1f}%"></i>' if ghost is not None else ""
    return f'<div class="jf-meter">{g}<i style="width:{w:.1f}%"></i></div>'


def bar_list(items: list[dict], max_value: Optional[float] = None, show_state: bool = False, compact_rows: bool = False,
             fmt_value=pct) -> str:
    """items: {label, value, state?('have'|'miss'|'none'), right?, tip?}"""
    if not items:
        return '<p class="jf-muted">No data.</p>'
    m = max_value if max_value is not None else max(i["value"] for i in items) or 1e-9
    rows = []
    for it in items:
        st_ = ""
        if show_state:
            s = it.get("state") or "none"
            st_ = f'<span class="jf-state {s}">{icon("check", 11) if s == "have" else icon("plus", 11) if s == "miss" else ""}</span>'
        right = it.get("right") if it.get("right") is not None else fmt_value(it["value"])
        tip = f' title="{esc(it["tip"])}"' if it.get("tip") else ""
        rows.append(f'<div class="jf-bar"{tip}><div class="bl">{st_}<span class="t">{esc(it["label"])}</span></div>'
                    f'{meter(it["value"] / m)}<div class="bv">{esc(right)}</div></div>')
    return f'<div class="jf-bars {"compact" if compact_rows else ""}">' + "".join(rows) + "</div>"


SEG = ["var(--viz-1)", "var(--viz-2)", "var(--viz-3)", "var(--viz-4)", "var(--viz-5)", "var(--viz-6)", "var(--viz-7)", "var(--viz-8)"]


def seg_bar(parts: list[tuple]) -> str:
    """parts: [(label, value, count_or_None)]"""
    shown = [(i, p) for i, p in enumerate(parts) if p[1] > 0]
    total = sum(p[1] for _, p in shown) or 1
    blocks, legend = [], []
    for i, (label, value, count) in shown:
        share = value / total
        tip = f"{label}: {pct(share)}" + (f" ({fmt(count)} postings)" if count is not None else "")
        blocks.append(f'<div class="{"ink" if i % 8 == 3 else ""}" style="flex:{value};background:{SEG[i % 8]}" title="{esc(tip)}">'
                      f'{pct(share) if share >= 0.09 else ""}</div>')
        legend.append(f'<span><i style="background:{SEG[i % 8]}"></i>{esc(label)}</span>')
    return f'<div class="jf-seg">{"".join(blocks)}</div><div class="jf-legend">{"".join(legend)}</div>'


def stat(label: str, value: str, sub: str = "", ic: str = "") -> str:
    return card(f'<div class="jf-stat"><div class="label">{icon(ic, 15) if ic else ""}{esc(label)}</div>'
                f'<div class="value">{esc(value)}</div>{f"<div class=sub>{esc(sub)}</div>" if sub else ""}</div>', "tight")


def callout(inner_html: str, kind: str = "", ic: str = "info") -> str:
    return f'<div class="jf-callout {kind}">{icon(ic, 16)}<div>{inner_html}</div></div>'


def empty(ic: str, title: str, text: str) -> str:
    return card(f'<div class="jf-empty"><div class="ei">{icon(ic, 26)}</div><b>{esc(title)}</b><p>{esc(text)}</p></div>')


def links(items: list[dict], limit: int = 5) -> str:
    return '<div class="jf-links">' + "".join(
        f'<a href="{esc(l["url"])}" target="_blank" rel="noopener noreferrer">{icon("book", 12)} {esc(l["label"])}</a>'
        for l in items[:limit]) + "</div>"


def req_badges(req: dict) -> str:
    out = []
    e, x = req.get("education"), req.get("experience")
    if e:
        if e.get("meets_share") is not None:
            ok = e["meets_share"] >= 0.6
            out.append(badge(f"Education {'fits' if ok else 'gap'} · {pct(e['meets_share'])}", "good" if ok else "warn",
                             f"{pct(e['stated_share'])} of postings state an education requirement; you meet {pct(e['meets_share'])} of those", "grad"))
        else:
            out.append(badge(f"Usually {e['typical']}", "", f"{pct(e['stated_share'])} of postings state one", "grad"))
    if x:
        if x.get("meets_share") is not None:
            ok = x["meets_share"] >= 0.6
            out.append(badge(f"Experience {'fits' if ok else 'gap'} · median {x['median_years']}y", "good" if ok else "warn",
                             f"Median stated requirement {x['median_years']} years ({pct(x['stated_share'])} of postings state one); you meet {pct(x['meets_share'])}", "clock"))
        else:
            out.append(badge(f"Median {x['median_years']} yrs asked", "", f"{pct(x['stated_share'])} of postings state years", "clock"))
    return "".join(out)
