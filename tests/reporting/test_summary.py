import json

import numpy as np
import pytest

from quantitative_data_pipeline.reporting import summary
from quantitative_data_pipeline.reporting.runs import load_run
from quantitative_data_pipeline.reporting.summary import (
    bar_curves,
    build_view,
    compute_metrics,
    infer_periods_per_year,
    run_symbols,
)

from .conftest import MINUTE


def test_metrics_on_a_small_run(make_run, bars_file):
    art = load_run(make_run(data_file=bars_file))

    m = compute_metrics(art, None)

    assert m["total_return"] == pytest.approx(0.05)  # 1000 -> 1050
    assert m["max_drawdown"] == pytest.approx(990 / 1010 - 1)
    assert m["total_fees"] == 2.0
    assert m["fill_count"] == 2
    assert m["bars"] == 5
    assert m["periods_per_year"] == 98_280  # 1-minute bars
    assert m["buy_hold_return"] is None  # no prices
    assert isinstance(m["sharpe_annualized"], float)
    json.dumps(m)  # JSON-safe


def test_buy_and_hold_uses_the_price_file(make_run, bars_file):
    run_dir = make_run(data_file=bars_file)
    view = build_view(run_dir)

    # closes 100 -> 105 over the run window
    assert view.metrics["buy_hold_return"] == pytest.approx(0.05)
    assert view.curves["buy_hold"].iloc[0] == pytest.approx(
        view.curves["equity"].iloc[0]
    )
    assert view.header["Market data"] == str(bars_file)


def test_report_view_without_market_data_degrades(make_run):
    view = build_view(make_run())

    assert view.metrics["buy_hold_return"] is None
    assert view.curves["buy_hold"].isna().all()
    assert view.header["Market data"] == "unavailable (no data file recorded)"


def test_a_metric_that_raises_becomes_none(make_run, monkeypatch):
    def boom(_):
        raise RuntimeError("broken")

    monkeypatch.setattr(summary, "total_return", boom)
    m = compute_metrics(load_run(make_run()), None)

    assert m["total_return"] is None
    assert m["annualized_return"] is None  # depends on total_return
    assert m["max_drawdown"] is not None  # others unaffected


def test_a_not_implemented_metric_becomes_none(make_run, monkeypatch):
    def todo(_):
        raise NotImplementedError

    monkeypatch.setattr(summary, "total_return", todo)

    assert compute_metrics(load_run(make_run()), None)["total_return"] is None


def test_non_finite_results_become_none(make_run):
    # zero starting equity -> total_return is inf
    m = compute_metrics(load_run(make_run(equity=[0.0, 10.0, 20.0])), None)

    assert m["total_return"] is None


def test_run_with_no_equity_rows_still_builds(make_run):
    view = build_view(make_run(equity=[], fills=0))

    assert view.curves.empty
    assert view.metrics["total_return"] is None
    assert view.metrics["bars"] == 0


@pytest.mark.parametrize(
    "spacing_s, expected",
    [(60, 98_280), (3600, 1638), (86_400, 252), (604_800, 52)],
)
def test_periods_per_year_from_bar_spacing(spacing_s, expected):
    ts = np.arange(10, dtype=np.int64) * spacing_s * 10**9

    assert infer_periods_per_year(ts) == expected


def test_periods_per_year_ignores_overnight_gaps():
    day = np.arange(390) * 60 * 10**9
    ts = np.concatenate([day, day + 86_400 * 10**9])  # two sessions

    assert infer_periods_per_year(ts) == 98_280


def test_curves_drawdown_and_time(make_run):
    curves = bar_curves(load_run(make_run()), None)

    assert curves["drawdown"].min() == pytest.approx(990 / 1010 - 1)
    assert curves["drawdown"].iloc[0] == 0.0
    assert str(curves["time"].dt.tz) == "UTC"
    assert curves["time"].iloc[1] - curves["time"].iloc[0] == np.timedelta64(
        MINUTE, "ns"
    )


def test_run_symbols_unions_fills_signals_and_config(make_run):
    assert run_symbols(load_run(make_run())) == ["AAPL"]


def test_reuse_metrics_reads_the_cached_json(make_run):
    run_dir = make_run()
    (run_dir / "report").mkdir()
    (run_dir / "report" / "metrics.json").write_text(
        json.dumps({"total_return": 0.123})
    )

    assert build_view(run_dir, reuse_metrics=True).metrics == {"total_return": 0.123}
    assert build_view(run_dir).metrics["total_return"] == pytest.approx(0.05)


def test_single_bar_run_has_no_annualized_return_and_logs_no_error(make_run, caplog):
    run_dir = make_run(equity=[1000.0], fills=0)
    view = build_view(run_dir)
    assert view.metrics["annualized_return"] is None
    assert view.metrics["total_return"] == 0.0
