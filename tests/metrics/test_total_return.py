import math

import numpy as np
import pandas as pd
import pytest

from quantitative_data_pipeline.metrics.core import total_return


def make_equity(values: list[float], datetime_index: bool = False) -> pd.DataFrame:
    df = pd.DataFrame({"equity": values})
    if datetime_index:
        df.index = pd.date_range("2024-01-01", periods=len(values), freq="D")
    return df


@pytest.mark.parametrize("datetime_index", [False, True])
@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([100.0, 110.0], 0.10),  # simple gain
        ([100.0, 50.0], -0.50),  # loss
        ([100.0, 100.0], 0.0),  # flat
        ([100.0, 200.0, 300.0], 2.0),  # tripled
        ([100.0, 0.0], -1.0),  # wipeout
        ([1000.0, 1250.0], 0.25),  # non-100 starting capital
    ],
)
def test_total_return_is_a_fraction(values, expected, datetime_index):
    result = total_return(make_equity(values, datetime_index))
    assert result == pytest.approx(expected)


def test_total_return_uses_only_first_and_last_points():
    # Large intermediate drawdown and spike must not affect the result.
    result = total_return(make_equity([100.0, 10.0, 500.0, 120.0]))
    assert result == pytest.approx(0.20)


def test_total_return_single_row_is_zero():
    assert total_return(make_equity([100.0])) == pytest.approx(0.0)


def test_total_return_ignores_other_columns():
    df = make_equity([100.0, 150.0])
    df["cash"] = [1.0, 999.0]
    assert total_return(df) == pytest.approx(0.50)


def test_total_return_does_not_mutate_input():
    df = make_equity([100.0, 120.0])
    before = df.copy()
    total_return(df)
    pd.testing.assert_frame_equal(df, before)


def test_total_return_missing_equity_column_raises():
    with pytest.raises(KeyError):
        total_return(pd.DataFrame({"cash": [1.0, 2.0]}))


def test_total_return_empty_is_nan():
    # A run that failed before any event leaves no equity rows.
    assert np.isnan(total_return(pd.DataFrame({"equity": []})))


@pytest.mark.filterwarnings("ignore:divide by zero:RuntimeWarning")
def test_total_return_zero_starting_equity_is_not_finite():
    # Division by zero start: document current behavior (inf/nan, no exception).
    result = total_return(make_equity([0.0, 10.0]))
    assert not math.isfinite(result)
