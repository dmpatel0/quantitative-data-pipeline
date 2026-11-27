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
    """Total return as a fraction (0.10 == +10%); inf if the starting equity is 0."""
    equity_series = to_bar_equity(equity_df)

    if equity_series.iloc[0] == 0:
        return np.inf

    return (equity_series.iloc[-1] - equity_series.iloc[0]) / equity_series.iloc[0]


def annualized_return(total_return_frac: float, periods_per_year: int, n: int) -> float:
    """Compound a total return (a fraction, not a percent) earned over `n` periods."""
    return (1 + total_return_frac) ** (periods_per_year / n) - 1


def benchmark_bah(input_data_df: pd.DataFrame) -> tuple[float, float]:
    raise NotImplementedError


def sharpe_ratio(
    equity_df: pd.DataFrame, return_period: int, n: int, risk_free_rate: float = 0.0432
) -> float:
    equity_series = to_bar_equity(equity_df)
    shifted_equity = equity_series.shift(return_period).dropna()
    periodic_returns = (equity_series / shifted_equity) - 1

    return (np.mean(periodic_returns) - (risk_free_rate / n)) / periodic_returns.std(
        ddof=1
    )


def annualized_sharpe_ratio(sharpe: float, n: int) -> float:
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
