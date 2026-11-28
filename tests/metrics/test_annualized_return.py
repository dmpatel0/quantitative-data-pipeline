import pytest

from quantitative_data_pipeline.metrics.core import annualized_return

# annualized_return(x, P, n) = (1 + x) ** (P / n) - 1
#   x: total return as a FRACTION (0.10 == 10%)
#   P: periods per year
#   n: number of periods in the backtest window


@pytest.mark.parametrize(
    ("total", "periods_per_year", "periods_held", "expected"),
    [
        (0.10, 252, 252, 0.10),  # held exactly one year: annualized == total
        (0.21, 252, 504, 0.10),  # 1.21 ** (1/2) - 1: two years
        (0.331, 252, 756, 0.10),  # 1.331 ** (1/3) - 1: three years
        (0.10, 252, 126, 0.21),  # half a year compounds up: 1.1 ** 2 - 1
        (1.00, 252, 1008, 2**0.25 - 1),  # doubling over four years
    ],
)
def test_known_values(total, periods_per_year, periods_held, expected):
    assert annualized_return(total, periods_per_year, periods_held) == pytest.approx(
        expected
    )


def test_works_for_intraday_periods():
    # 1-minute bars: 98,280 per year; a 390-bar (one session) window
    periods_per_year, window = 252 * 390, 390

    result = annualized_return(0.001, periods_per_year, window)

    assert result == pytest.approx(1.001**252 - 1)


def test_zero_return_annualizes_to_zero():
    assert annualized_return(0.0, 252, 100) == 0.0


def test_losses_annualize_to_a_negative_rate():
    # 0.81 ** (1/2) - 1 == -0.10
    assert annualized_return(-0.19, 252, 504) == pytest.approx(-0.10)


def test_total_loss_annualizes_to_minus_one():
    assert annualized_return(-1.0, 252, 100) == -1.0


@pytest.mark.parametrize("total", [-0.5, -0.1, 0.0, 0.25, 3.0])
@pytest.mark.parametrize("periods_held", [63, 252, 504, 2520])
def test_compounding_the_annual_rate_recovers_the_total_return(total, periods_held):
    annual = annualized_return(total, 252, periods_held)

    assert (1 + annual) ** (periods_held / 252) - 1 == pytest.approx(total)


def test_longer_window_means_lower_annualized_return_for_a_gain():
    rates = [annualized_return(0.50, 252, n) for n in (126, 252, 504, 1260)]

    assert rates == sorted(rates, reverse=True)


def test_longer_window_means_higher_annualized_return_for_a_loss():
    rates = [annualized_return(-0.50, 252, n) for n in (126, 252, 504, 1260)]

    assert rates == sorted(rates)


def test_returns_a_real_float():
    assert isinstance(annualized_return(0.10, 252, 504), float)
