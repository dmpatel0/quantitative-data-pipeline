"""Input bars for a run (benchmark, price context). Optional: may be missing."""

from collections.abc import Sequence
from pathlib import Path

import duckdb
import pandas as pd
from loguru import logger

from ..sources.parquet_data_source import TIME_COLUMN, _quote


def candidate_paths(run_info: dict, override: str | Path | None = None) -> list[Path]:
    """Where to look for the run's input bars, in priority order."""
    paths = []
    if override:
        paths.append(Path(override))
    recorded = (run_info.get("data_file") or {}).get("path")
    if recorded:
        paths.append(Path(recorded))
    return paths


def _read_parquet(
    path: Path, symbols: Sequence[str], start_ns: int, end_ns: int
) -> pd.DataFrame:
    # Filename and filters are bound parameters; only the constant column name is quoted in.
    time = _quote(TIME_COLUMN)
    # Files may use any casing (yfinance: Open..Volume; the replay source accepts lowercase
    # too); DuckDB matches case-insensitively, so alias to one fixed casing for the report.
    sql = (
        f"SELECT {time} AS ts, symbol, Open AS Open, High AS High, Low AS Low, "
        f"Close AS Close, Volume AS Volume "
        f"FROM read_parquet(?) WHERE {time} BETWEEN ? AND ?"
    )
    params: list = [str(path), start_ns, end_ns]
    if symbols:
        sql += " AND list_contains(?, symbol)"
        params.append(list(symbols))
    sql += f" ORDER BY {time}, symbol"
    con = duckdb.connect()
    try:
        return con.execute(sql, params).df()
    finally:
        con.close()


def load_prices(
    run_info: dict,
    symbols: Sequence[str],
    start_ns: int,
    end_ns: int,
    override: str | Path | None = None,
) -> pd.DataFrame | None:
    """Bars for `symbols` in [start_ns, end_ns]: ts, symbol, Open..Volume.

    Tries `override`, then the path recorded in run.json; None if neither works.
    The (symbols, window) signature is the seam a database source will answer.
    The file that was used is in `result.attrs["source"]`.
    """
    for path in candidate_paths(run_info, override):
        if not path.is_file():
            level = "warning" if override and path == Path(override) else "info"
            logger.log(level.upper(), "Market data file not found: {}", path)
            continue
        try:
            df = _read_parquet(path, symbols, start_ns, end_ns)
        except Exception:
            logger.exception("Could not read market data from {}", path)
            continue
        if df.empty:
            logger.warning(
                "No bars for {} in the run window in {}", list(symbols), path
            )
            continue
        df.attrs["source"] = str(path)
        logger.info("Market data: {} ({} rows)", path, len(df))
        return df
    return None
