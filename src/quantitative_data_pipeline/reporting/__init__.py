"""Reports for a finished run: a static HTML + metrics.json in the run dir, or a Dash app.

Importing this package needs only pandas; plotly/dash (the `reports` extra) are
imported when a report is actually built.
"""

import json
from pathlib import Path

from loguru import logger

from .runs import find_latest_run, list_runs, load_run

__all__ = ["generate_report", "find_latest_run", "list_runs", "load_run"]


def generate_report(
    run_dir: str | Path | None = None,
    *,
    logs_root: str | Path = "logs",
    market_data: str | Path | None = None,
) -> Path:
    """Write <run_dir>/report/{metrics.json,report.html}; return the html path.

    run_dir=None uses the latest run under logs_root. Missing market data only
    removes the benchmark; it never fails the report.
    """
    from .figures import build_html
    from .summary import build_view

    run_dir = Path(run_dir) if run_dir is not None else find_latest_run(logs_root)
    view = build_view(run_dir, market_data)

    out_dir = run_dir / "report"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "metrics.json").write_text(
        json.dumps(view.metrics, indent=2), encoding="utf-8"
    )
    report = out_dir / "report.html"
    report.write_text(
        build_html(view.header, view.metrics, view.curves, view.fills), encoding="utf-8"
    )
    logger.info("Report for {} written", run_dir.name)
    return report
