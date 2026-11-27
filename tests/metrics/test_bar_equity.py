import pandas as pd
import pytest

from quantitative_data_pipeline.metrics.core import (
    sharpe_ratio,
    to_bar_equity,
    total_return,
)

DAILY = 252


def make_log(rows: list[tuple[int, float]]) -> pd.DataFrame:
    """Per-event equity log: (ts, equity) rows, as the session records them."""
    return pd.DataFrame(rows, columns=["ts", "equity"])


def test_takes_the_last_row_for_each_timestamp():
    # two tickers per bar: the second row is the fully updated value
    log = make_log([(1, 100.0), (1, 101.0), (2, 102.0), (2, 99.0)])

    result = to_bar_equity(log)

    assert result.to_dict() == {1: 101.0, 2: 99.0}


def test_result_is_one_row_per_timestamp_in_time_order():
    log = make_log([(3, 3.0), (1, 1.0), (2, 2.0), (2, 2.5), (1, 1.5)])

    result = to_bar_equity(log)

    assert list(result.index) == [1, 2, 3]
    assert result.index.is_unique


def test_out_of_order_rows_keep_the_last_recorded_row_per_timestamp():
    log = make_log([(2, 20.0), (1, 10.0), (2, 21.0), (1, 11.0)])

    assert to_bar_equity(log).to_dict() == {1: 11.0, 2: 21.0}


def test_does_not_invent_rows_for_gaps_in_time():
    one_minute, overnight = 60_000_000_000, 17 * 3_600_000_000_000
    log = make_log([(0, 100.0), (one_minute, 101.0), (one_minute + overnight, 102.0)])

    assert len(to_bar_equity(log)) == 3


def test_frame_without_ts_is_returned_as_is():
    df = pd.DataFrame({"equity": [100.0, 101.0, 102.0]})

    pd.testing.assert_series_equal(to_bar_equity(df), df["equity"])


def test_does_not_mutate_input():
    log = make_log([(2, 20.0), (1, 10.0), (1, 11.0)])
    before = log.copy()

    to_bar_equity(log)

    pd.testing.assert_frame_equal(log, before)


def test_missing_equity_column_raises():
    with pytest.raises(KeyError):
        to_bar_equity(pd.DataFrame({"ts": [1, 2], "cash": [1.0, 2.0]}))


# --- metrics use the per-bar series -------------------------------------------


def test_total_return_ignores_intermediate_rows_within_a_bar():
    # first row of bar 2 is a stale partial valuation; only the last counts
    log = make_log([(1, 100.0), (2, 80.0), (2, 110.0)])

    assert total_return(log) == pytest.approx(0.10)


def test_total_return_starts_from_the_last_row_of_the_first_bar():
    log = make_log([(1, 90.0), (1, 100.0), (2, 110.0)])

    assert total_return(log) == pytest.approx(0.10)


def test_sharpe_matches_the_equivalent_one_row_per_bar_frame():
    per_event = make_log(
        [
            (1, 100.0),
            (1, 100.0),
            (2, 95.0),
            (2, 110.0),
            (3, 90.0),
            (3, 99.0),
            (4, 108.9),
        ]
    )
    per_bar = pd.DataFrame({"equity": [100.0, 110.0, 99.0, 108.9]})

    assert sharpe_ratio(per_event, 1, DAILY, risk_free_rate=0.0) == pytest.approx(
        sharpe_ratio(per_bar, 1, DAILY, risk_free_rate=0.0)
    )


def test_sharpe_would_differ_without_resampling():
    # guards the point of the change: the stale intermediate rows change the answer
    per_event = make_log(
        [(1, 100.0), (2, 70.0), (2, 110.0), (3, 60.0), (3, 99.0), (4, 108.9)]
    )
    naive = pd.DataFrame({"equity": per_event["equity"]})

    assert sharpe_ratio(per_event, 1, DAILY, risk_free_rate=0.0) != pytest.approx(
        sharpe_ratio(naive, 1, DAILY, risk_free_rate=0.0)
    )
