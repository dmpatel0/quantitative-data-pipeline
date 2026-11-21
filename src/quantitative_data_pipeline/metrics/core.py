import pandas as pd
import numpy as np

def total_return(equity_df: pd.DataFrame):
    equity_series = equity_df["equity"]

    if equity_series.iloc[0] == 0:
        return np.inf

    return (
        (equity_series.iloc[-1] - equity_series.iloc[0]) / equity_series.iloc[0] * 100
    )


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
