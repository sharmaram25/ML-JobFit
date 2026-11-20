"""Design system: CSS variables for light & dark, component styles, and Streamlit widget polish."""

from __future__ import annotations

import streamlit as st

DARK = """
--surface:#141821; --surface-2:#1a1f2a; --surface-3:#242a37; --line:rgba(255,255,255,.08); --line-2:rgba(255,255,255,.14);
--text:#eef1f6; --text-2:#b6bdcb; --muted:#8a93a3; --accent:#5b8cff; --accent-2:#22d3ee; --accent-soft:rgba(91,140,255,.15);
--accent-line:rgba(91,140,255,.4); --good:#2fbf71; --good-soft:rgba(47,191,113,.14); --good-line:rgba(47,191,113,.38);
--warn:#f5b32b; --warn-soft:rgba(245,179,43,.13); --warn-line:rgba(245,179,43,.4); --bad:#ef5d5d;
--viz-1:#3987e5; --viz-2:#d95926; --viz-3:#199e70; --viz-4:#c98500; --viz-5:#d55181; --viz-6:#0ca30c; --viz-7:#9085e9; --viz-8:#e66767;
--track:rgba(57,135,229,.16); --glow-1:rgba(91,140,255,.16); --glow-2:rgba(34,211,238,.08);
--shadow:0 1px 0 rgba(255,255,255,.03) inset, 0 10px 30px -14px rgba(0,0,0,.7);
"""
LIGHT = """
--surface:#ffffff; --surface-2:#f5f6f9; --surface-3:#eceef3; --line:rgba(15,23,42,.09); --line-2:rgba(15,23,42,.16);
--text:#0c111b; --text-2:#46506a; --muted:#747e93; --accent:#2f6bff; --accent-2:#0891b2; --accent-soft:rgba(47,107,255,.09);
--accent-line:rgba(47,107,255,.32); --good:#138a4b; --good-soft:rgba(19,138,75,.09); --good-line:rgba(19,138,75,.3);
--warn:#b77400; --warn-soft:rgba(234,160,0,.11); --warn-line:rgba(183,116,0,.35); --bad:#d03b3b;
--viz-1:#2a78d6; --viz-2:#eb6834; --viz-3:#1baf7a; --viz-4:#eda100; --viz-5:#e87ba4; --viz-6:#008300; --viz-7:#6250d6; --viz-8:#e34948;
--track:rgba(42,120,214,.13); --glow-1:rgba(47,107,255,.09); --glow-2:rgba(6,182,212,.06);
--shadow:0 1px 2px rgba(15,23,42,.05), 0 8px 24px -14px rgba(15,23,42,.18);
"""

CSS = """
.stApp { background: radial-gradient(1000px 480px at 15% -8%, var(--glow-1), transparent 60%),
         radial-gradient(800px 420px at 100% 0%, var(--glow-2), transparent 60%), var(--app-bg); }
.block-container { padding-top: 4.2rem; max-width: 1320px; }
h1, h2, h3 { letter-spacing: -0.02em; }
[data-testid="stSidebar"] { border-right: 1px solid var(--line); }
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-radius: 16px; }
.stButton > button, .stDownloadButton > button, .stLinkButton > a { border-radius: 10px; font-weight: 550; }
.stButton > button[kind="primary"] { background: linear-gradient(135deg, var(--accent), color-mix(in srgb, var(--accent) 70%, var(--accent-2)));
  border: 0; box-shadow: 0 8px 22px -10px var(--accent); }
[data-testid="stMetricValue"] { font-weight: 700; letter-spacing: -0.03em; }
[data-testid="stExpander"] details { border-radius: 12px; }

.jf, .jf * { box-sizing: border-box; }
.jf { color: var(--text); font-size: 14.5px; line-height: 1.55; }
.jf a { color: var(--accent); text-decoration: none; }
.jf-card { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 20px; box-shadow: var(--shadow); margin-bottom: 14px; }
.jf-card.tight { padding: 14px 16px; }
.jf-muted { color: var(--muted); } .jf-t2 { color: var(--text-2); } .jf-num { font-variant-numeric: tabular-nums; }
.jf-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.jf-between { justify-content: space-between; }
.jf-eyebrow { display: inline-flex; align-items: center; gap: 7px; font-size: 12px; font-weight: 650; letter-spacing: .06em; text-transform: uppercase; color: var(--accent); margin-bottom: 6px; }
.jf-title { font-size: 28px; font-weight: 720; letter-spacing: -0.025em; line-height: 1.15; margin: 0; }
.jf-h { font-size: 15.5px; font-weight: 650; display: flex; align-items: center; gap: 8px; margin: 0 0 12px; }
.jf-h svg { color: var(--muted); } .jf-h .hint { margin-left: auto; font-weight: 450; font-size: 12.5px; color: var(--muted); }
.jf-tag { font-size: 11px; font-weight: 650; letter-spacing: .05em; text-transform: uppercase; color: var(--muted); }
.jf-grad { background: linear-gradient(100deg, var(--accent) 10%, var(--accent-2) 90%); -webkit-background-clip: text; background-clip: text; color: transparent; }
.jf-divider { height: 1px; background: var(--line); margin: 14px 0; }

.jf-hero { position: relative; overflow: hidden; border-radius: 24px; padding: 48px 44px; border: 1px solid var(--line); background: var(--surface);
  background-image: radial-gradient(700px 300px at 85% 0%, var(--glow-1), transparent 70%), radial-gradient(500px 260px at 0% 100%, var(--glow-2), transparent 70%); margin-bottom: 18px; }
.jf-hero::before { content: ""; position: absolute; inset: 0; pointer-events: none; opacity: .55;
  background-image: linear-gradient(var(--line) 1px, transparent 1px), linear-gradient(90deg, var(--line) 1px, transparent 1px); background-size: 44px 44px;
  -webkit-mask-image: radial-gradient(ellipse at 70% 30%, #000 0%, transparent 65%); mask-image: radial-gradient(ellipse at 70% 30%, #000 0%, transparent 65%); }
.jf-hero-in { position: relative; display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 36px; align-items: center; }
.jf-hero h1 { font-size: clamp(30px, 4vw, 50px); font-weight: 760; letter-spacing: -0.035em; line-height: 1.06; margin: 0; padding: 0; }
.jf-hero .lead { font-size: 16.5px; color: var(--text-2); margin-top: 14px; max-width: 560px; }
.jf-proof { display: flex; gap: 18px; margin-top: 22px; flex-wrap: wrap; color: var(--muted); font-size: 12.5px; }
.jf-proof span { display: inline-flex; align-items: center; gap: 6px; } .jf-proof svg { color: var(--good); }
.jf-demo { border-radius: 18px; border: 1px solid var(--line-2); background: var(--surface-2); padding: 16px 18px; box-shadow: 0 30px 70px -28px rgba(0,0,0,.6); animation: jf-float 7s ease-in-out infinite; }
.jf-demo + .jf-demo { margin: 12px 0 0 34px; animation-delay: -3.5s; }
@keyframes jf-float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }

.jf-stat .label { font-size: 12.5px; color: var(--muted); font-weight: 550; display: flex; align-items: center; gap: 7px; }
.jf-stat .value { font-size: 27px; font-weight: 720; letter-spacing: -0.03em; line-height: 1.15; margin-top: 2px; }
.jf-stat .sub { font-size: 12.5px; color: var(--text-2); }
.jf-feature .ficon { width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center; background: var(--accent-soft); color: var(--accent); border: 1px solid var(--accent-line); margin-bottom: 10px; }
.jf-feature b { font-size: 15px; } .jf-feature p { color: var(--text-2); font-size: 13.5px; margin: 6px 0 0; }

.jf-chips { display: flex; flex-wrap: wrap; gap: 7px; }
.jf-chip { display: inline-flex; align-items: center; gap: 6px; height: 28px; padding: 0 11px; border-radius: 99px; font-size: 12.8px; font-weight: 520;
  border: 1px solid var(--line-2); background: var(--surface-2); color: var(--text); white-space: nowrap; max-width: 100%; }
.jf-chip > span { overflow: hidden; text-overflow: ellipsis; } .jf-chip.sm { height: 25px; font-size: 12px; padding: 0 9px; }
.jf-chip.have { background: var(--good-soft); border-color: var(--good-line); } .jf-chip.have svg { color: var(--good); }
.jf-chip.miss { background: var(--warn-soft); border-color: var(--warn-line); border-style: dashed; } .jf-chip.miss svg { color: var(--warn); }
.jf-chip .meta { color: var(--muted); font-size: 11.5px; font-weight: 500; }
.jf-badge { display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 8px; border-radius: 7px; font-size: 11.5px; font-weight: 600;
  background: var(--surface-3); color: var(--text-2); white-space: nowrap; }
.jf-badge.high, .jf-badge.good { background: var(--good-soft); color: var(--good); }
.jf-badge.medium, .jf-badge.accent { background: var(--accent-soft); color: var(--accent); }
.jf-badge.low, .jf-badge.warn { background: var(--warn-soft); color: var(--warn); }

.jf-gauge { position: relative; display: inline-grid; place-items: center; flex-shrink: 0; }
.jf-gauge svg { transform: rotate(-90deg); } .jf-gauge .track { stroke: var(--surface-3); }
.jf-gauge .bar { animation: jf-gauge 1.1s cubic-bezier(.2,.8,.2,1) both; }
@keyframes jf-gauge { from { stroke-dashoffset: var(--c); } }
.jf-gauge .center { position: absolute; inset: 0; display: grid; place-items: center; text-align: center; line-height: 1; }
.jf-gauge .center b { font-weight: 730; letter-spacing: -0.03em; color: var(--text); }
.jf-gauge .center small { display: block; color: var(--muted); font-size: 10px; margin-top: 3px; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; }

.jf-meter { height: 8px; border-radius: 99px; background: var(--track); overflow: hidden; position: relative; }
.jf-meter > i { position: absolute; inset: 0 auto 0 0; border-radius: 99px; background: var(--viz-1); animation: jf-grow .8s cubic-bezier(.2,.8,.2,1) both; }
.jf-meter > i.ghost { background: color-mix(in srgb, var(--viz-1) 35%, transparent); }
@keyframes jf-grow { from { width: 0; } }
.jf-bars { display: flex; flex-direction: column; gap: 1px; }
.jf-bar { display: grid; grid-template-columns: minmax(120px, 1.2fr) minmax(70px, 1.5fr) 52px; align-items: center; gap: 12px; padding: 5px 8px; margin: 0 -8px; border-radius: 9px; }
.jf-bar:hover { background: var(--surface-2); }
.jf-bars.compact .jf-bar { grid-template-columns: minmax(0, 2.4fr) minmax(36px, 1fr) 40px; gap: 8px; padding: 3px 8px; }
.jf-bar .bl { display: flex; align-items: center; gap: 8px; min-width: 0; font-size: 13.3px; }
.jf-bar .bl .t { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.jf-bar .bv { text-align: right; font-size: 12.5px; color: var(--text-2); font-variant-numeric: tabular-nums; }
.jf-state { width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center; flex-shrink: 0; }
.jf-state.have { background: var(--good-soft); color: var(--good); } .jf-state.miss { border: 1.5px dashed var(--warn-line); color: var(--warn); }
.jf-state.none { border: 1.5px solid var(--line-2); }

.jf-seg { display: flex; gap: 2px; height: 28px; border-radius: 6px; overflow: hidden; }
.jf-seg > div { min-width: 2px; display: flex; align-items: center; padding-left: 8px; font-size: 11.5px; font-weight: 650; color: #fff; white-space: nowrap; overflow: hidden; border-radius: 4px; }
.jf-seg > div.ink { color: #0b0b0b; }
.jf-legend { display: flex; flex-wrap: wrap; gap: 6px 14px; margin-top: 10px; font-size: 12.5px; color: var(--text-2); }
.jf-legend span { display: inline-flex; align-items: center; gap: 6px; } .jf-legend i { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }

.jf-kv { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 14px 0 12px; }
.jf-kv .k { font-size: 11.5px; color: var(--muted); font-weight: 650; text-transform: uppercase; letter-spacing: .05em; margin-bottom: 6px; display: flex; gap: 5px; align-items: center; }
.jf-why { font-size: 13px; color: var(--text-2); } .jf-why b { color: var(--text); font-weight: 600; }
.jf-rank { width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; font-weight: 700; font-size: 15px; background: var(--surface-2); border: 1px solid var(--line); color: var(--text-2); }
.jf-rank.top { background: linear-gradient(135deg, var(--accent), var(--accent-2)); color: #fff; border: 0; }
.jf-name { font-size: 17px; font-weight: 680; letter-spacing: -0.01em; }
.jf-meta { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12.5px; color: var(--muted); margin-top: 4px; align-items: center; }
.jf-meta span { display: inline-flex; align-items: center; gap: 5px; }

.jf-callout { display: flex; gap: 11px; padding: 12px 14px; border-radius: 12px; border: 1px solid var(--line); background: var(--surface-2); font-size: 13.3px; color: var(--text-2); margin: 6px 0; }
.jf-callout svg { margin-top: 2px; color: var(--accent); flex-shrink: 0; } .jf-callout b { color: var(--text); }
.jf-callout.warn { border-color: var(--warn-line); background: var(--warn-soft); } .jf-callout.warn svg { color: var(--warn); }
.jf-callout.good { border-color: var(--good-line); background: var(--good-soft); } .jf-callout.good svg { color: var(--good); }

.jf-list { display: flex; flex-direction: column; }
.jf-li { display: flex; align-items: center; gap: 12px; padding: 9px 0; border-bottom: 1px solid var(--line); font-size: 13.5px; }
.jf-li:last-child { border-bottom: 0; } .jf-li .t { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.jf-posting { display: flex; flex-direction: column; gap: 8px; padding: 14px; border-radius: 13px; border: 1px solid var(--line); background: var(--surface-2); margin-bottom: 10px; height: calc(100% - 10px); }
.jf-posting b { font-size: 14px; } .jf-posting .co { font-size: 12.5px; color: var(--muted); }
.jf-step { padding: 14px 16px; border-radius: 13px; border: 1px solid var(--line); background: var(--surface-2); }
.jf-step .gain { font-weight: 700; color: var(--good); font-size: 13px; font-variant-numeric: tabular-nums; }
.jf-links { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 9px; }
.jf-links a { font-size: 12px; padding: 3px 9px; border-radius: 7px; background: var(--surface); border: 1px solid var(--line); color: var(--text-2) !important; display: inline-flex; gap: 5px; align-items: center; }
.jf-links a:hover { color: var(--accent) !important; border-color: var(--accent-line); }
.jf-phase { display: flex; align-items: center; gap: 10px; margin: 18px 0 8px; }
.jf-phase .dot { width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; font-size: 12px; font-weight: 700; color: #fff; background: linear-gradient(135deg, var(--accent), var(--accent-2)); }

.jf-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 13px; }
.jf-table th, .jf-table td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--line); color: var(--text); }
.jf-table th { color: var(--muted); font-weight: 650; font-size: 11.5px; text-transform: uppercase; letter-spacing: .04em; }
.jf-table td.n, .jf-table th.n { text-align: right; font-variant-numeric: tabular-nums; }
.jf-table td.cell { text-align: center; padding: 4px; font-variant-numeric: tabular-nums; } .jf-table td.cell > div { border-radius: 6px; padding: 6px 4px; }
.jf-table tr.best td { background: var(--accent-soft); }
.jf-brand { display: flex; align-items: center; gap: 11px; padding: 2px 0 6px; }
.jf-brand b { font-size: 17px; letter-spacing: -0.02em; display: block; line-height: 1.1; color: var(--text); } .jf-brand small { color: var(--muted); font-size: 12px; }
.jf-empty { text-align: center; padding: 46px 20px; } .jf-empty .ei { width: 56px; height: 56px; border-radius: 16px; display: inline-grid; place-items: center; background: var(--accent-soft); color: var(--accent); margin-bottom: 10px; }
.jf-empty b { font-size: 18px; display: block; margin-bottom: 6px; } .jf-empty p { color: var(--text-2); max-width: 460px; margin: 0 auto; }
.jf-reveal { animation: jf-reveal .5s cubic-bezier(.2,.8,.2,1) both; }
@keyframes jf-reveal { from { opacity: 0; transform: translateY(8px); } }
@media (prefers-reduced-motion: reduce) { .jf *, .jf { animation: none !important; } }
@media (max-width: 1000px) { .jf-hero-in { grid-template-columns: minmax(0,1fr); } .jf-hero-vis { display: none; } .jf-kv { grid-template-columns: minmax(0,1fr); } .jf-hero { padding: 30px 22px; } }
"""


def theme_type() -> str:
    """The theme the browser is actually showing; falls back to the configured base theme."""
    try:
        t = st.context.theme.type
        if t in ("light", "dark"):
            return t
    except Exception:
        pass
    try:
        return "light" if st.get_option("theme.base") == "light" else "dark"
    except Exception:
        return "dark"


def inject() -> None:
    mode = theme_type()
    variables = LIGHT if mode == "light" else DARK
    app_bg = "#ffffff" if mode == "light" else "#0b0e14"
    st.markdown(f"<style>:root {{ {variables} --app-bg:{app_bg}; }}{CSS}</style>", unsafe_allow_html=True)


def plotly_layout(**extra) -> dict:
    light = theme_type() == "light"
    text = "#46506a" if light else "#b6bdcb"
    grid = "#e6e7ec" if light else "#262a33"
    base = dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Inter, system-ui, -apple-system, Segoe UI, sans-serif", size=12, color=text),
                margin=dict(l=10, r=10, t=10, b=10),
                xaxis=dict(gridcolor=grid, zerolinecolor=grid, linecolor=grid),
                yaxis=dict(gridcolor=grid, zerolinecolor=grid, linecolor=grid),
                hoverlabel=dict(bgcolor="#ffffff" if light else "#1a1f2a", font_color="#0c111b" if light else "#eef1f6",
                                bordercolor=grid),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
    base.update(extra)
    return base


def viz(i: int) -> str:
    light = theme_type() == "light"
    dark_cols = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"]
    light_cols = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
    return (light_cols if light else dark_cols)[i % 8]
