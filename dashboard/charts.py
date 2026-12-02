"""Построение интерактивных графиков Plotly в едином стиле."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

BLUE = "#69A7E8"
TEAL = "#45B69C"
AMBER = "#F2B866"
RED = "#E87979"
GRID = "rgba(148,163,184,.16)"
FONT = "#E7EDF5"
MUTED = "#AAB7C7"


def _polish(fig, height=380):
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif", color=FONT, size=12),
        title=dict(font=dict(size=16, color=FONT), x=0, xanchor="left"),
        margin=dict(l=12, r=24, t=54, b=16), height=height,
        xaxis=dict(showgrid=True, gridcolor=GRID, zeroline=False, title_font=dict(color=MUTED), tickfont=dict(color=MUTED)),
        yaxis=dict(showgrid=False, zeroline=False, title_font=dict(color=MUTED), tickfont=dict(color=MUTED)),
        hoverlabel=dict(bgcolor="#172333", bordercolor="#334155", font_color=FONT),
    )
    return fig


def bar(data: pd.DataFrame, x: str, y: str, title: str, horizontal: bool = False, color: str = BLUE, height: int = 420):
    if horizontal:
        fig = px.bar(data, x=x, y=y, orientation="h", title=title, text=x)
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
    else:
        fig = px.bar(data, x=x, y=y, title=title, text=y)
    fig.update_traces(marker_color=color, marker_line_width=0, textposition="outside", cliponaxis=False,
                      textfont=dict(color=FONT, size=11), hovertemplate="%{y}: %{x:,}<extra></extra>" if horizontal else None)
    return _polish(fig, height)


def split_donut(research: int, control: int):
    fig = go.Figure(go.Pie(
        labels=["Исследовательская", "Контрольная"], values=[research, control], hole=.68,
        marker=dict(colors=[BLUE, TEAL], line=dict(color="#111827", width=3)),
        textinfo="percent", textposition="inside",
        hovertemplate="%{label}: %{value:,} записей (%{percent})<extra></extra>"))
    fig.update_layout(title="Разделение корпуса по записям", showlegend=True,
                      legend=dict(orientation="h", y=-.08, x=.5, xanchor="center", font=dict(color=MUTED)),
                      annotations=[dict(text=f"{research + control:,}".replace(",", " "), x=.5, y=.53,
                                        font=dict(size=25, color=FONT), showarrow=False),
                                   dict(text="записей", x=.5, y=.43, font=dict(size=11, color=MUTED), showarrow=False)])
    return _polish(fig, 360)


def benchmark_chart(data: pd.DataFrame, y: str, title: str, y_title: str):
    fig = px.line(data, x="records", y=y, markers=True, title=title, hover_data=[c for c in ["sources", "html_kb"] if c in data])
    fig.update_traces(line=dict(color=BLUE, width=3), marker=dict(size=10, color=TEAL, line=dict(color="#0F172A", width=2)))
    fig.update_layout(xaxis_title="Извлечено записей", yaxis_title=y_title)
    return _polish(fig, 330)


def status_donut(data: pd.DataFrame):
    labels = {"ok": "Успешно", "pilot": "Пилот", "rejected": "Отклонено"}
    colors = {"Успешно": TEAL, "Пилот": AMBER, "Отклонено": RED}
    view = data.copy()
    view["status_label"] = view["status"].map(labels).fillna(view["status"])
    fig = px.pie(view, names="status_label", values="count", hole=.65, title="Статусы кандидатов в источники",
                 color="status_label", color_discrete_map=colors)
    fig.update_traces(textinfo="percent", hovertemplate="%{label}: %{value} (%{percent})<extra></extra>")
    return _polish(fig, 330)
