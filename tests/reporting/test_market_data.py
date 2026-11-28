from quantitative_data_pipeline.reporting.market_data import (
    candidate_paths,
    load_prices,
)

from .conftest import MINUTE, T0, make_bars

FULL = (T0, T0 + 10 * MINUTE)


def test_override_wins_over_the_recorded_path(tmp_path, bars_file):
    other = make_bars(tmp_path / "other.parquet", closes=(1.0, 2.0, 3.0, 4.0, 5.0))
    info = {"data_file": {"path": str(bars_file)}}

    df = load_prices(info, ["AAPL"], *FULL, override=other)

    assert df.attrs["source"] == str(other)
    assert df["Close"].iloc[0] == 1.0


def test_falls_back_to_the_path_recorded_in_run_json(bars_file):
    df = load_prices({"data_file": {"path": str(bars_file)}}, ["AAPL"], *FULL)

    assert df.attrs["source"] == str(bars_file)
    assert list(df.columns) == [
        "ts",
        "symbol",
        "Open",
        "High",
        "Low",
        "Close",
        "Volume",
    ]


def test_a_missing_override_falls_through_to_the_recorded_path(tmp_path, bars_file):
    info = {"data_file": {"path": str(bars_file)}}

    df = load_prices(info, ["AAPL"], *FULL, override=tmp_path / "nope.parquet")

    assert df.attrs["source"] == str(bars_file)


def test_returns_none_when_nothing_is_available(tmp_path):
    assert load_prices({}, ["AAPL"], *FULL) is None
    assert load_prices({"data_file": None}, ["AAPL"], *FULL) is None
    assert (
        load_prices(
            {"data_file": {"path": str(tmp_path / "gone.parquet")}}, ["AAPL"], *FULL
        )
        is None
    )


def test_filters_by_symbol_and_window(bars_file):
    info = {"data_file": {"path": str(bars_file)}}

    window = load_prices(info, ["AAPL"], T0 + MINUTE, T0 + 3 * MINUTE)
    assert list(window["ts"]) == [T0 + MINUTE, T0 + 2 * MINUTE, T0 + 3 * MINUTE]

    assert load_prices(info, ["MSFT"], *FULL) is None  # no rows -> unavailable


def test_candidate_paths_order():
    info = {"data_file": {"path": "/recorded.parquet"}}

    assert [str(p) for p in candidate_paths(info, "/override.parquet")] == [
        "/override.parquet",
        "/recorded.parquet",
    ]
    assert candidate_paths({}) == []
