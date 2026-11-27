import numpy as np
import pandas as pd
import pytest

from quantitative_data_pipeline.metrics.core import (
    annualized_sharpe_ratio,
    sharpe_ratio,
)

# sharpe_ratio(equity_df, return_period, n, risk_free_rate)
#   return_period: rows between the two equity points of each return
#   n:             periods per year for that return period (converts the annual
#                  risk-free rate to a per-period rate)
# Uses the SAMPLE standard deviation (ddof=1).

DAILY = 252


def make_equity(values, datetime_index: bool = False) -> pd.DataFrame:
    df = pd.DataFrame({"equity": values})
    if datetime_index:
        df.index = pd.date_range("2024-01-01", periods=len(values), freq="D")
    return df


def expected_sharpe(values, period: int, n: int = DAILY, rf: float = 0.0) -> float:
    """Independent reference: periodic returns -> (mean - rf/n) / sample std."""
    v = np.asarray(values, dtype=float)
    r = v[period:] / v[:-period] - 1
    return (r.mean() - rf / n) / r.std(ddof=1)


# Returns are exactly +10%, -10%, +10%: mean = 0.1/3, sample std = 0.1*sqrt(12)/3,
# so Sharpe (rf=0) = 1 / (2*sqrt(3)).
ALTERNATING = [100.0, 110.0, 99.0, 108.9]
ALTERNATING_SHARPE = 1 / (2 * np.sqrt(3))

SERIES = [100.0, 101.0, 100.5, 102.0, 103.0, 102.5]


def test_known_value_with_zero_risk_free_rate():
    result = sharpe_ratio(make_equity(ALTERNATING), 1, DAILY, risk_free_rate=0.0)

    assert result == pytest.approx(ALTERNATING_SHARPE)


@pytest.mark.parametrize("datetime_index", [False, True])
def test_index_type_does_not_matter(datetime_index):
    eq = make_equity(ALTERNATING, datetime_index)

    assert sharpe_ratio(eq, 1, DAILY, risk_free_rate=0.0) == pytest.approx(
        ALTERNATING_SHARPE
    )


@pytest.mark.parametrize("period", [1, 2, 3])
def test_return_period_sets_the_return_horizon(period):
    values = [100.0, 102.0, 101.0, 105.0, 104.0, 108.0, 107.0, 111.0]

    result = sharpe_ratio(make_equity(values), period, DAILY, risk_free_rate=0.0)

    assert result == pytest.approx(expected_sharpe(values, period))


def test_is_invariant_to_starting_capital():
    small = sharpe_ratio(make_equity(ALTERNATING), 1, DAILY, risk_free_rate=0.0)
    large = sharpe_ratio(
        make_equity([v * 1000 for v in ALTERNATING]), 1, DAILY, risk_free_rate=0.0
    )

    assert large == pytest.approx(small)


def test_losing_equity_curve_has_negative_sharpe():
    values = [100.0, 98.0, 97.0, 95.0, 94.0, 90.0]

    assert sharpe_ratio(make_equity(values), 1, DAILY, risk_free_rate=0.0) < 0


def test_annual_risk_free_rate_is_converted_to_the_return_period():
    annual_rf = 0.0252

    result = sharpe_ratio(make_equity(SERIES), 1, DAILY, risk_free_rate=annual_rf)

    assert result == pytest.approx(expected_sharpe(SERIES, 1, DAILY, rf=annual_rf))


def test_higher_risk_free_rate_lowers_sharpe():
    eq = make_equity(SERIES)

    low = sharpe_ratio(eq, 1, DAILY, risk_free_rate=0.0)
    high = sharpe_ratio(eq, 1, DAILY, risk_free_rate=0.05)

    assert high < low


def test_more_periods_per_year_means_a_smaller_per_period_risk_free_rate():
    eq = make_equity(SERIES)

    daily = sharpe_ratio(eq, 1, 252, risk_free_rate=0.05)
    minutely = sharpe_ratio(eq, 1, 252 * 390, risk_free_rate=0.05)

    assert minutely > daily


def test_default_risk_free_rate_is_applied():
    eq = make_equity(SERIES)

    assert sharpe_ratio(eq, 1, DAILY) == sharpe_ratio(
        eq, 1, DAILY, risk_free_rate=0.0432
    )
    assert sharpe_ratio(eq, 1, DAILY) < sharpe_ratio(eq, 1, DAILY, risk_free_rate=0.0)


def test_uses_sample_standard_deviation():
    # ddof=1 vs ddof=0 differ by sqrt(n / (n - 1)) for n = 3 returns
    population = np.sqrt(3 / 2) * sharpe_ratio(
        make_equity(ALTERNATING), 1, DAILY, risk_free_rate=0.0
    )

    assert population == pytest.approx(1 / np.sqrt(8))


def test_does_not_mutate_input():
    df = make_equity(ALTERNATING)
    before = df.copy()

    sharpe_ratio(df, 1, DAILY, risk_free_rate=0.0)

    pd.testing.assert_frame_equal(df, before)


def test_ignores_other_columns():
    df = make_equity(ALTERNATING)
    df["cash"] = [5.0, 1.0, 9.0, 2.0]

    assert sharpe_ratio(df, 1, DAILY, risk_free_rate=0.0) == pytest.approx(
        ALTERNATING_SHARPE
    )


def test_missing_equity_column_raises():
    with pytest.raises(KeyError):
        sharpe_ratio(pd.DataFrame({"cash": [1.0, 2.0, 3.0]}), 1, DAILY)


@pytest.mark.filterwarnings("ignore:invalid value:RuntimeWarning")
def test_zero_volatility_is_not_finite():
    # Flat equity: 0 / 0. Documents current behavior (nan, no exception).
    flat = make_equity([100.0, 100.0, 100.0, 100.0])

    assert not np.isfinite(sharpe_ratio(flat, 1, DAILY, risk_free_rate=0.0))


# --- annualized_sharpe_ratio ---------------------------------------------------


@pytest.mark.parametrize("n", [1, 252, 252 * 390])
def test_annualization_scales_by_sqrt_n(n):
    assert annualized_sharpe_ratio(1.0, n) == pytest.approx(np.sqrt(n))


@pytest.mark.parametrize("value", [-2.0, -0.5, 0.0, 0.3, 1.7])
def test_annualization_is_linear_and_sign_preserving(value):
    assert annualized_sharpe_ratio(value, DAILY) == pytest.approx(
        value * np.sqrt(DAILY)
    )


def test_annualizing_a_computed_daily_sharpe():
    daily = sharpe_ratio(make_equity(ALTERNATING), 1, DAILY, risk_free_rate=0.0)

    assert annualized_sharpe_ratio(daily, DAILY) == pytest.approx(np.sqrt(252 / 12))
