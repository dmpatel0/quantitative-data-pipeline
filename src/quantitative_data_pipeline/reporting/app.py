"""Dash app to browse runs under logs/. Start with `python -m ...reporting serve`."""

from functools import lru_cache
from pathlib import Path

from dash import Dash, Input, Output, dcc, html
from loguru import logger

from .figures import (
    MAX_STATIC_FILL_ROWS,
    annualization_note,
    drawdown_figure,
    equity_figure,
    fills_table,
    kpi_items,
)
from .runs import list_runs
from .summary import RunView, build_view

_KPI_STYLE = {
    "border": "1px solid #ddd",
    "borderRadius": "6px",
    "padding": "0.6rem 1rem",
    "minWidth": "8rem",
}


_CELL = {
    "padding": "0.25rem 0.6rem",
    "borderBottom": "1px solid #eee",
    "textAlign": "right",
}


def build_content(view: RunView) -> list:
    """Dash components for one run (the same figures the static report uses)."""
    header = html.Table(
        [
            html.Tr(
                [
                    html.Th(k, style={"textAlign": "left", "paddingRight": "1.5rem"}),
                    html.Td(str(v)),
                ]
            )
            for k, v in view.header.items()
        ]
    )
    kpis = html.Div(
        [
            html.Div(
                [
                    html.Div(label, style={"fontSize": "0.8rem", "color": "#666"}),
                    html.Div(value, style={"fontSize": "1.4rem", "fontWeight": 600}),
                ],
                style=_KPI_STYLE,
            )
            for label, value in kpi_items(view.metrics)
        ],
        style={
            "display": "flex",
            "flexWrap": "wrap",
            "gap": "0.75rem",
            "margin": "1.5rem 0",
        },
    )
    fills = fills_table(view.fills.head(MAX_STATIC_FILL_ROWS))
    # Plain table: dash_table.DataTable is deprecated and due to be removed from Dash.
    fills_el = (
        html.Table(
            [html.Thead(html.Tr([html.Th(c, style=_CELL) for c in fills.columns]))]
            + [
                html.Tbody(
                    [
                        html.Tr([html.Td(v, style=_CELL) for v in row])
                        for row in fills.itertuples(index=False)
                    ]
                )
            ],
            style={"borderCollapse": "collapse", "fontSize": "0.85rem"},
        )
        if len(fills)
        else html.P("No fills.")
    )
    shown = (
        html.P(
            f"Showing the first {MAX_STATIC_FILL_ROWS:,} of {len(view.fills):,} fills.",
            style={"color": "#666", "fontSize": "0.85rem"},
        )
        if len(view.fills) > MAX_STATIC_FILL_ROWS
        else None
    )
    return [
        header,
        kpis,
        html.P(
            annualization_note(view.metrics),
            style={"color": "#666", "fontSize": "0.85rem"},
        ),
        dcc.Graph(figure=equity_figure(view.curves)),
        dcc.Graph(figure=drawdown_figure(view.curves)),
        html.H2("Fills"),
        shown,
        fills_el,
    ]


def create_app(
    logs_root: str | Path = "logs",
    initial_run: str | Path | None = None,
    market_data: str | Path | None = None,
) -> Dash:
    @lru_cache(maxsize=8)
    def load(
        run_dir: str, mtime_ns: int
    ) -> RunView:  # mtime in the key: reload if the run's files change
        return build_view(run_dir, market_data, reuse_metrics=True)

    def layout() -> html.Div:
        # Called on every page load, so runs created after startup show up on refresh.
        runs = [str(p) for p in list_runs(logs_root)]
        if initial_run is not None and str(initial_run) not in runs:
            runs.insert(0, str(initial_run))  # a run outside logs_root
        default = (
            str(initial_run) if initial_run is not None else (runs[0] if runs else None)
        )
        return html.Div(
            [
                html.H1("Run reports"),
                dcc.Dropdown(
                    id="run",
                    options=[{"label": Path(r).name, "value": r} for r in runs],
                    value=default,
                    clearable=False,
                    placeholder="No completed runs found",
                ),
                html.Div(id="content", style={"marginTop": "1rem"}),
            ],
            style={"maxWidth": "1100px", "margin": "2rem auto", "padding": "0 1rem"},
        )

    app = Dash(__name__, title="Run reports")
    app.layout = layout

    @app.callback(Output("content", "children"), Input("run", "value"))
    def render(run_dir):
        if not run_dir:
            return html.P(f"No completed runs found under {logs_root}.")
        try:
            files = [
                Path(run_dir) / "run.json",
                Path(run_dir) / "report" / "metrics.json",
            ]
            mtime = max(f.stat().st_mtime_ns for f in files if f.is_file())
            return build_content(load(run_dir, mtime))
        except Exception as exc:
            logger.exception("Could not render {}", run_dir)
            return html.Pre(f"Could not render {run_dir}: {exc}")

    return app
