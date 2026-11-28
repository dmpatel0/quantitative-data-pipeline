"""Metrics, per-bar curves and the header for one run. Pandas only, no plotting."""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger

from ..metrics.core import (
    annualized_return,
    annualized_sharpe_ratio,
    sharpe_ratio,
    to_bar_equity,
    total_return,
)
from .market_data import candidate_paths, load_prices
from .runs import RunArtifacts, load_run

RISK_FREE_RATE = 0.0432  # same default as metrics.core.sharpe_ratio
TRADING_DAYS = 252
SESSION_SECONDS = 6.5 * 3600  # US equities regular session
DAY_SECONDS = 86400


def bar_equity(equity: pd.DataFrame) -> pd.Series:
    """One equity value per bar timestamp, indexed by ts (epoch ns)."""
    if equity.empty or "equity" not in equity.columns:
        return pd.Series(dtype=float)
    return to_bar_equity(equity)


def infer_periods_per_year(ts_ns: np.ndarray) -> int:
    """Annualization factor from the median bar spacing (not shown by run.json).

    Intraday: 252 sessions x bars per 6.5h session (1m bars -> 98,280).
    Daily: 252. Slower than daily: calendar-year count (weekly -> 52).
    """
    if len(ts_ns) < 2:
        return TRADING_DAYS
    spacing = float(np.median(np.diff(ts_ns))) / 1e9
    if spacing <= 0:
        return TRADING_DAYS
    if spacing >= 20 * 3600:
        if spacing <= 4 * DAY_SECONDS:
            return TRADING_DAYS
        return round(365.25 * DAY_SECONDS / spacing)
    return max(1, round(TRADING_DAYS * SESSION_SECONDS / spacing))


def _safe(name: str, fn: Callable[[], float | None]) -> float | None:
    """Run one metric. Any failure, or a non-finite result, becomes None ('n/a')."""
    try:
        value = fn()
        if value is None:
            return None
        value = float(value)
    except NotImplementedError:
        logger.info("Metric {} is not implemented yet", name)
        return None
    except Exception:
        logger.exception("Metric {} failed", name)
        return None
    return value if math.isfinite(value) else None


def _buy_hold(eq: pd.Series, prices: pd.DataFrame | None) -> pd.Series:
    """Equal-weight buy-and-hold equity on the strategy's bar index, same start value."""
    nan = pd.Series(np.nan, index=eq.index)
    if prices is None or prices.empty or eq.empty:
        return nan
    close = prices.pivot_table(
        index="ts", columns="symbol", values="Close", aggfunc="last"
    ).sort_index()
    close = close.reindex(close.index.union(eq.index)).ffill().reindex(eq.index)
    first = close.apply(
        lambda s: s.loc[s.first_valid_index()] if s.notna().any() else np.nan
    )
    growth = (close / first).mean(
        axis=1
    )  # mean over symbols, skipping not-yet-listed ones
    return growth * eq.iloc[0]


def bar_curves(art: RunArtifacts, prices: pd.DataFrame | None) -> pd.DataFrame:
    """Per-bar `time` (UTC), `equity`, `drawdown` and `buy_hold` (NaN without prices)."""
    eq = bar_equity(art.equity)
    df = pd.DataFrame(
        {
            "time": pd.to_datetime(eq.index, unit="ns", utc=True),
            "equity": eq.to_numpy(dtype=float),
            "drawdown": (eq / eq.cummax() - 1).to_numpy(dtype=float),
            "buy_hold": _buy_hold(eq, prices).to_numpy(dtype=float),
        }
    )
    return df


def compute_metrics(art: RunArtifacts, prices: pd.DataFrame | None) -> dict:
    """Flat, JSON-safe dict. A metric that can't be computed is None."""
    eq = bar_equity(art.equity)
    ppy = infer_periods_per_year(eq.index.to_numpy()) if len(eq) else TRADING_DAYS
    curves = bar_curves(art, prices)

    total = _safe("total_return", lambda: total_return(art.equity))
    fees = float(art.fills["fee"].sum()) if "fee" in art.fills.columns else 0.0

    def buy_hold_return():
        bh = curves["buy_hold"].dropna()
        return bh.iloc[-1] / bh.iloc[0] - 1 if len(bh) else None

    return {
        "total_return": total,
        "annualized_return": _safe(
            "annualized_return",
            # Needs at least two bars (one elapsed period); otherwise n/a, not an error.
            lambda: (
                None
                if total is None or len(eq) < 2
                else annualized_return(total, ppy, len(eq) - 1)
            ),
        ),
        "buy_hold_return": _safe("buy_hold_return", buy_hold_return),
        "sharpe_annualized": _safe(
            "sharpe_annualized",
            lambda: annualized_sharpe_ratio(
                sharpe_ratio(art.equity, ppy, RISK_FREE_RATE), ppy
            ),
        ),
        "max_drawdown": _safe("max_drawdown", lambda: curves["drawdown"].min()),
        "total_fees": fees,
        "fill_count": len(art.fills),
        "bars": len(eq),
        "periods_per_year": ppy,
        "risk_free_rate": RISK_FREE_RATE,
    }


def run_symbols(art: RunArtifacts) -> list[str]:
    """Symbols the run traded or was configured for (run.json doesn't record them directly)."""
    symbols: set[str] = set()
    for table in (art.fills, art.signals):
        if "symbol" in table.columns:
            symbols.update(table["symbol"].unique())
    strategies = (
        (art.run_info.get("config") or {})
        .get("portfolio_config", {})
        .get("strategies", [])
    )
    for strategy in strategies:
        symbols.update(strategy.get("symbols", []))
    return sorted(symbols)


def describe_run(art: RunArtifacts, prices: pd.DataFrame | None, override=None) -> dict:
    """Ordered label -> text for the report header."""
    info = art.run_info
    code = info.get("exit_code")
    status = (
        "unknown"
        if code is None
        else ("OK" if code == 0 else f"FAILED (exit code {code})")
    )
    if prices is not None:
        market = prices.attrs.get("source", "loaded")
    else:
        tried = [str(p) for p in candidate_paths(info, override)]
        market = (
            "unavailable (tried: " + ", ".join(tried) + ")"
            if tried
            else "unavailable (no data file recorded)"
        )
    return {
        "Run": art.run_id,
        "Status": status,
        "Started": info.get("started_at", "n/a"),
        "Finished": info.get("finished_at", "n/a"),
        "Git commit": (info.get("git_commit") or "n/a")[:10],
        "Market data": market,
    }


@dataclass(frozen=True)
class RunView:
    header: dict
    metrics: dict
    curves: pd.DataFrame
    fills: pd.DataFrame


def build_view(
    run_dir: str | Path,
    market_data: str | Path | None = None,
    *,
    reuse_metrics: bool = False,
) -> RunView:
    """Everything a report shows for one run. Missing market data is not an error."""
    art = load_run(run_dir)

    prices = None
    eq = bar_equity(art.equity)
    if len(eq):
        prices = load_prices(
            art.run_info,
            run_symbols(art),
            int(eq.index.min()),
            int(eq.index.max()),
            market_data,
        )

    metrics = None
    cached = art.run_dir / "report" / "metrics.json"
    # A cached metrics.json was computed with its own market data; with an explicit
    # override the benchmark may differ, so recompute.
    if reuse_metrics and market_data is None and cached.is_file():
        try:
            metrics = json.loads(cached.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("Ignoring unreadable {}", cached)
    if metrics is None:
        metrics = compute_metrics(art, prices)

    return RunView(
        header=describe_run(art, prices, market_data),
        metrics=metrics,
        curves=bar_curves(art, prices),
        fills=art.fills,
    )
