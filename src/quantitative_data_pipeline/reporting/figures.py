"""Plotly figures, KPI formatting and the static HTML page. No Dash imports."""

import html
import math

import pandas as pd
import plotly.graph_objects as go

MAX_STATIC_FILL_ROWS = 1000
_WEBGL_ABOVE = 20_000  # points; plain SVG traces get slow beyond this

# (metrics key, label, format)
KPIS = [
    ("total_return", "Total return", "pct"),
    ("annualized_return", "Annualized return", "pct"),
    ("buy_hold_return", "Buy & hold return", "pct"),
    ("sharpe_annualized", "Sharpe (annualized)", "ratio"),
    ("max_drawdown", "Max drawdown", "pct"),
    ("total_fees", "Total fees", "currency"),
    ("fill_count", "Fills", "int"),
]


def format_metric(value, fmt: str) -> str:
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "n/a"
    if fmt == "pct":
        return f"{value * 100:.2f}%"
    if fmt == "ratio":
        return f"{value:.2f}"
    if fmt == "currency":
        return f"${value:,.2f}"
    return f"{int(value):,}"


def kpi_items(metrics: dict) -> list[tuple[str, str]]:
    return [(label, format_metric(metrics.get(key), fmt)) for key, label, fmt in KPIS]


def annualization_note(metrics: dict) -> str:
    return (
        f"Annualized with {metrics.get('periods_per_year', 'n/a')} periods per year "
        f"(inferred from bar spacing) and a {metrics.get('risk_free_rate', 0) * 100:.2f}% "
        "risk-free rate. Returns are computed on one equity value per bar."
    )


def _scatter(**kwargs):
    n = len(kwargs["x"])
    return (go.Scattergl if n > _WEBGL_ABOVE else go.Scatter)(mode="lines", **kwargs)


def _base_layout(fig: go.Figure, title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title=title,
        yaxis_title=y_title,
        template="plotly_white",
        hovermode="x unified",
        margin={"l": 60, "r": 20, "t": 50, "b": 40},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1,
        },
    )
    return fig


def equity_figure(curves: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(_scatter(x=curves["time"], y=curves["equity"], name="Strategy"))
    if curves["buy_hold"].notna().any():
        fig.add_trace(
            _scatter(
                x=curves["time"],
                y=curves["buy_hold"],
                name="Buy & hold",
                line={"dash": "dot"},
            )
        )
    return _base_layout(fig, "Equity", "Equity ($)")


def drawdown_figure(curves: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        _scatter(
            x=curves["time"],
            y=curves["drawdown"],
            name="Drawdown",
            fill="tozeroy",
            line={"color": "#c0392b"},
        )
    )
    fig.update_yaxes(tickformat=".1%")
    return _base_layout(fig, "Drawdown", "From running peak")


def fills_table(fills: pd.DataFrame) -> pd.DataFrame:
    """Display copy of fills: UTC timestamps as text, prices rounded."""
    df = fills.copy()
    if "ts" in df.columns:
        df["ts"] = pd.to_datetime(df["ts"], unit="ns", utc=True).dt.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    for col in ("qty", "price", "ref_price", "fee"):
        if col in df.columns:
            df[col] = df[col].round(4)
    return df


def build_html(
    header: dict, metrics: dict, curves: pd.DataFrame, fills: pd.DataFrame
) -> str:
    """Self-contained report page: plotly.js is embedded once, so it opens offline."""
    esc = html.escape
    head = "".join(
        f"<tr><th>{esc(k)}</th><td>{esc(str(v))}</td></tr>" for k, v in header.items()
    )
    kpis = "".join(
        f'<div class="kpi"><div class="label">{esc(label)}</div>'
        f'<div class="value">{esc(value)}</div></div>'
        for label, value in kpi_items(metrics)
    )
    equity = equity_figure(curves).to_html(full_html=False, include_plotlyjs=True)
    drawdown = drawdown_figure(curves).to_html(full_html=False, include_plotlyjs=False)

    table = fills_table(fills.head(MAX_STATIC_FILL_ROWS))
    fills_html = (
        table.to_html(index=False, border=0, classes="fills")
        if len(table)
        else "<p>No fills.</p>"
    )
    note = (
        f"<p class='note'>Showing the first {MAX_STATIC_FILL_ROWS:,} of {len(fills):,} fills.</p>"
        if len(fills) > MAX_STATIC_FILL_ROWS
        else ""
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Run report {esc(str(header.get("Run", "")))}</title>
<style>
 body {{ font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 1100px; padding: 0 1rem; color: #222; }}
 table.header th {{ text-align: left; padding-right: 1.5rem; color: #555; font-weight: 600; }}
 .kpis {{ display: flex; flex-wrap: wrap; gap: .75rem; margin: 1.5rem 0; }}
 .kpi {{ border: 1px solid #ddd; border-radius: 6px; padding: .6rem 1rem; min-width: 8rem; }}
 .kpi .label {{ font-size: .8rem; color: #666; }} .kpi .value {{ font-size: 1.4rem; font-weight: 600; }}
 .note {{ color: #666; font-size: .85rem; }}
 table.fills {{ border-collapse: collapse; font-size: .85rem; }}
 table.fills th, table.fills td {{ padding: .25rem .6rem; border-bottom: 1px solid #eee; text-align: right; }}
</style></head><body>
<h1>Run report</h1>
<table class="header">{head}</table>
<div class="kpis">{kpis}</div>
<p class="note">{esc(annualization_note(metrics))}</p>
{equity}
{drawdown}
<h2>Fills</h2>{note}
{fills_html}
</body></html>
"""
