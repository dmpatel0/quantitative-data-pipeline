import numpy as np
import pandas as pd


def to_bar_equity(equity_df: pd.DataFrame) -> pd.Series:
    """Collapse the per-event equity log into one equity value per bar timestamp.

    The pipeline records an equity row for every event, so with several tickers a
    single `ts` has several rows (valued before all tickers' prices for that bar
    have arrived). The last row per `ts` is the fully updated value. Groups on the
    `ts` values that exist, so gaps (overnight, missing bars) are not filled with
    invented rows. A frame with no `ts` column is taken as already one row per bar.
    """
    if "ts" not in equity_df.columns:
        return equity_df["equity"]

    return equity_df.sort_values("ts", kind="stable").groupby("ts")["equity"].last()


def total_return(equity_df: pd.DataFrame) -> float:
    """Total return as a fraction (0.10 == +10%); inf if the starting equity is 0.

    NaN if there is no equity data (e.g. the run failed before any event).
    """
    equity_series = to_bar_equity(equity_df)

    if equity_series.empty:
        return np.nan

    if equity_series.iloc[0] == 0:
        return np.inf

    return (equity_series.iloc[-1] - equity_series.iloc[0]) / equity_series.iloc[0]


def annualized_return(total_return_frac: float, periods_per_year: int, n: int) -> float:
    """Compound a total return (a fraction, not a percent) earned over `n` periods."""
    return (1 + total_return_frac) ** (periods_per_year / n) - 1


def benchmark_bah(input_data_df: pd.DataFrame) -> tuple[float, float]:
    raise NotImplementedError


def sharpe_ratio(
    equity_df: pd.DataFrame, n: int, risk_free_rate: float = 0.0432
) -> float:
    """Per-period Sharpe ratio of the bar-to-bar equity returns.

    Design: the bar grid *is* the return period. Returns are always computed
    between consecutive bars, so a 5-minute Sharpe comes from a 5-minute
    backtest (coarser bars are produced upstream by the data aggregator), never
    from re-sampling a finer one here.

    Args:
        equity_df: per-event equity log (see `to_bar_equity`).
        n: bars per year, used to convert the annual `risk_free_rate` to a
            per-bar rate (`risk_free_rate / n`).
        risk_free_rate: annual risk-free rate as a fraction (0.0432 == 4.32%).

    Returns:
        (mean return - risk_free_rate / n) / sample standard deviation (ddof=1),
        not annualized (see `annualized_sharpe_ratio`). Non-finite when the
        returns have zero variance or fewer than two returns exist.
    """
    periodic_returns = to_bar_equity(equity_df).pct_change().dropna()

    return (periodic_returns.mean() - risk_free_rate / n) / periodic_returns.std(ddof=1)


def annualized_sharpe_ratio(sharpe: float, n: int) -> float:
    """Scale a per-bar Sharpe to a year: multiply by sqrt(bars per year)."""
    return sharpe * np.sqrt(n)


# Total and annualized return. From the equity series.
# Benchmark comparison. Buy-and-hold on the same symbol and window, so you know whether the strategy beats doing nothing.
# Sharpe ratio. On returns from a fixed grid, with a stated annualization factor and risk-free rate.
# Sortino ratio. Like Sharpe, but it uses only downside volatility.
# Max drawdown, plus its duration. Depth, and how long equity stayed below the prior peak.
# Calmar ratio. Annualized return divided by max drawdown.

# Then the trade-level and cost metrics, once those work:

# Trade stats: trade count, win rate, average win and average loss, profit factor, expectancy, average holding period (all by round trip).
# Activity: turnover, time in market.
# Costs: total fees plus slippage, as a share of gross P&L, with net and gross return side by side.
