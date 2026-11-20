"""Plotly charts styled to match the design system (thin marks, recessive grid, hover on every mark)."""

from __future__ import annotations

import plotly.graph_objects as go

from .theme import plotly_layout, viz

CONFIG = {"displayModeBar": False, "responsive": True}


def opportunity_map(results: list[dict]) -> go.Figure:
    fig = go.Figure(go.Scatter(
        x=[r["match"] for r in results], y=[r["postings"] for r in results],
        mode="markers+text", text=[(r["name"][:24] + ("…" if len(r["name"]) > 24 else "")) if i < 5 else ""
                                   for i, r in enumerate(results)],
        textposition=["middle left" if r["match"] > 70 else "middle right" for r in results], textfont=dict(size=11),
        cliponaxis=False,
        marker=dict(size=[10 + 22 * r["coverage"] for r in results], color=viz(0), opacity=0.7,
                    line=dict(width=2, color="rgba(0,0,0,0)")),
        customdata=[[r["name"], r["coverage"] * 100, r["postings"]] for r in results],
        hovertemplate="<b>%{customdata[0]}</b><br>Match %{x:.0f}<br>Postings %{customdata[2]:,}<br>"
                      "Core coverage %{customdata[1]:.0f}%<extra></extra>"))
    fig.update_layout(**plotly_layout(height=300, margin=dict(l=10, r=10, t=10, b=40)))
    fig.update_xaxes(title="Match score", range=[min(r["match"] for r in results) - 3, 101])
    fig.update_yaxes(title="Postings (log scale)", type="log", dtick=1, tickformat=",d")
    return fig


def progress(trajectory: list[dict]) -> go.Figure:
    xs = [t["step"] for t in trajectory]
    labels = ["Today"] + [f"Step {t['step']}: {t['skill']}" for t in trajectory[1:]]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=[t["coverage"] * 100 for t in trajectory], name="Core coverage (%)",
                             mode="lines+markers", line=dict(color=viz(0), width=2), marker=dict(size=8),
                             fill="tozeroy", fillcolor="rgba(57,135,229,0.10)", customdata=labels,
                             hovertemplate="%{customdata}<br>Coverage %{y:.0f}%<extra></extra>"))
    fig.add_trace(go.Scatter(x=xs, y=[t["match"] for t in trajectory], name="Match score", mode="lines+markers",
                             line=dict(color=viz(2), width=2), marker=dict(size=8), customdata=labels,
                             hovertemplate="%{customdata}<br>Match %{y:.0f}<extra></extra>"))
    fig.update_layout(**plotly_layout(height=290, hovermode="x unified", margin=dict(l=10, r=10, t=36, b=10)))
    fig.update_yaxes(range=[0, 102])
    fig.update_xaxes(tickvals=xs, ticktext=["Now"] + [f"Step {x}" for x in xs[1:]])
    return fig


def experience_hist(hist: list[dict], user_years=None) -> go.Figure:
    years = [h["years"] for h in hist]
    colors = [viz(2) if user_years is not None and y <= user_years else viz(0) for y in years]
    fig = go.Figure(go.Bar(x=years, y=[h["postings"] for h in hist], marker=dict(color=colors, cornerradius=4),
                           width=0.6, hovertemplate="%{x} years: %{y:,} postings<extra></extra>"))
    fig.update_layout(**plotly_layout(height=220, bargap=0.3))
    fig.update_xaxes(title="Years of experience asked", dtick=1)
    fig.update_yaxes(title="Postings")
    return fig


def gap_radar(rows: list[dict], role_name: str) -> go.Figure:
    """Share of each skill area's demand that you cover (0-100%), against full coverage."""
    rows = rows[:7]
    cats = [r["category"] for r in rows]
    covered = [r["covered"] * 100 for r in rows]
    weight = [r["required"] * 100 for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(r=[100] * len(cats) + [100], theta=cats + cats[:1], name=f"Full {role_name} demand",
                                  line=dict(color=viz(0), width=2), fill="toself", fillcolor="rgba(57,135,229,0.07)",
                                  customdata=weight + weight[:1],
                                  hovertemplate="%{theta}<br>%{customdata:.0f}% of the role's core demand<extra></extra>"))
    fig.add_trace(go.Scatterpolar(r=covered + covered[:1], theta=cats + cats[:1], name="You cover", mode="lines+markers",
                                  line=dict(color=viz(2), width=2), marker=dict(size=8), fill="toself",
                                  fillcolor="rgba(25,158,112,0.22)", customdata=weight + weight[:1],
                                  hovertemplate="%{theta}<br>You cover %{r:.0f}% of this area<br>(area = %{customdata:.0f}% of demand)<extra></extra>"))
    lay = plotly_layout(height=380, margin=dict(l=60, r=60, t=30, b=50))
    lay.pop("xaxis")
    lay.pop("yaxis")
    lay["legend"] = dict(orientation="h", yanchor="top", y=-0.08, x=0.5, xanchor="center")
    fig.update_layout(**lay, polar=dict(bgcolor="rgba(0,0,0,0)",
                                        radialaxis=dict(range=[0, 100], ticksuffix="%", tickvals=[25, 50, 75, 100],
                                                        gridcolor="rgba(128,128,128,.25)", tickfont=dict(size=10)),
                                        angularaxis=dict(gridcolor="rgba(128,128,128,.25)")))
    return fig


def category_bars(cats: list[dict], title_value: str = "share") -> go.Figure:
    cats = list(reversed(cats))
    fig = go.Figure(go.Bar(y=[c["category"] for c in cats], x=[c[title_value] * 100 for c in cats], orientation="h",
                           marker=dict(color=viz(0), cornerradius=4), width=0.6,
                           hovertemplate="%{y}: %{x:.0f}%<extra></extra>"))
    fig.update_layout(**plotly_layout(height=40 + 30 * len(cats)))
    fig.update_xaxes(ticksuffix="%")
    return fig
