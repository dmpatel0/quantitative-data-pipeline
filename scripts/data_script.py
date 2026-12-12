# /// script
# requires-python = ">=3.10"
# dependencies = ["yfinance>=1.8.0", "pandas", "pyarrow"]
# ///
"""Download full daily history from Yahoo Finance into the data/ layout.

Run from the root of data/ (or pass --out):

    uv run download_daily.py tickers.txt
    uv run download_daily.py fortune.csv --limit 500
    uv run download_daily.py tickers.txt --interval 1h

Writes one file per ticker, rewritten on every run:

    ./<interval>/symbol=AAPL/bars.parquet   (e.g. ./1d/..., ./1h/...)

Intervals: 1d, 1h, 30m, 15m, 5m (Yahoo limits intraday history to 60-730 days).

Columns match what ParquetDataSource reads: time_ns (bar CLOSE, epoch ns UTC),
symbol, open, high, low, close, volume. Prices are split/dividend adjusted
(yfinance auto_adjust), so a re-download can shift old prices after a new dividend.

Ticker input: a text file with one ticker per line (# comments ok), or a CSV with
a `Ticker` or `Symbol` column.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yfinance as yf

# interval -> history window to request (Yahoo caps intraday lookback)
PERIODS = {"1d": "max", "1h": "730d", "30m": "60d", "15m": "60d", "5m": "60d"}
EXCHANGE_TZ = "America/New_York"
MARKET_CLOSE = pd.Timedelta(hours=16)  # half days close at 13:00; stamping 16:00 is the safe side

SCHEMA = pa.schema(
    [
        ("time_ns", pa.int64()),
        ("symbol", pa.string()),
        ("open", pa.float64()),
        ("high", pa.float64()),
        ("low", pa.float64()),
        ("close", pa.float64()),
        ("volume", pa.int64()),
    ]
)


def normalize(ticker: str) -> str:
    # Yahoo spells share classes with a dash: BRK.B -> BRK-B
    return ticker.strip().upper().replace(".", "-")


def read_tickers(path: Path, limit: int | None) -> list[str]:
    if path.suffix.lower() == ".csv":
        with path.open(newline="") as f:
            rows = list(csv.DictReader(f))
        if not rows:
            sys.exit(f"{path} is empty")
        col = next((c for c in rows[0] if c.strip().lower() in ("ticker", "symbol")), None)
        if col is None:
            sys.exit(f"{path} needs a 'Ticker' or 'Symbol' column, found {list(rows[0])}")
        raw = [r[col] or "" for r in rows]
    else:
        raw = [line.split("#")[0] for line in path.read_text().splitlines()]

    if limit:
        raw = raw[:limit]  # first N rows of the file (private companies have blank tickers)
    return list(dict.fromkeys(t for t in map(normalize, raw) if t))


def fetch(ticker: str, interval: str, retries: int = 3) -> pd.DataFrame:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            df = yf.Ticker(ticker).history(
                period=PERIODS[interval], interval=interval, auto_adjust=True, actions=False
            )
            if not df.empty:
                return df
            last_error = ValueError("no data returned")
        except Exception as e:  # network errors, rate limits, bad symbols
            last_error = e
        time.sleep(2**attempt)
    raise RuntimeError(str(last_error))


def to_table(ticker: str, df: pd.DataFrame, now: pd.Timestamp, interval: str) -> pa.Table:
    idx = df.index
    if interval == "1d":
        day = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
        # Stamp each daily bar at its session close, not midnight (midnight = lookahead).
        close_utc = (day + MARKET_CLOSE).tz_localize(EXCHANGE_TZ).tz_convert("UTC")
    else:
        # Intraday index is the bar OPEN; the bar closes one interval later.
        open_utc = idx.tz_localize(EXCHANGE_TZ) if idx.tz is None else idx
        close_utc = open_utc.tz_convert("UTC") + pd.Timedelta(interval)

    out = pd.DataFrame(
        {
            "time_ns": close_utc.as_unit("ns").asi8,
            "symbol": ticker,
            "open": df["Open"].to_numpy(),
            "high": df["High"].to_numpy(),
            "low": df["Low"].to_numpy(),
            "close": df["Close"].to_numpy(),
            "volume": df["Volume"].fillna(0).to_numpy(),
        }
    )
    out = out.dropna(subset=["open", "high", "low", "close"])
    out = out[out["time_ns"] <= now.value]  # drop a bar whose session hasn't closed yet
    out = out.drop_duplicates("time_ns", keep="last").sort_values("time_ns")
    out["volume"] = out["volume"].astype("int64")
    return pa.Table.from_pandas(out, schema=SCHEMA, preserve_index=False)


def write_atomic(table: pa.Table, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")  # *.tmp never matches a *.parquet glob
    pq.write_table(table, tmp, compression="zstd")
    os.replace(tmp, dest)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tickers", type=Path, help="text file (one per line) or CSV with Ticker/Symbol column")
    p.add_argument("--out", type=Path, default=Path("."), help="data root (default: current dir)")
    p.add_argument("--limit", type=int, help="use only the first N rows of the tickers file")
    p.add_argument("--skip-existing", action="store_true", help="don't re-download tickers that already have a file")
    p.add_argument("--delay", type=float, default=0.3, help="seconds between requests (default 0.3)")
    p.add_argument("--interval", choices=list(PERIODS), default="1d", help="bar size (default 1d)")
    args = p.parse_args()
    interval = args.interval

    tickers = read_tickers(args.tickers, args.limit)
    print(f"{len(tickers)} tickers -> {args.out.resolve() / interval}")

    failed: dict[str, str] = {}
    for i, ticker in enumerate(tickers, 1):
        dest = args.out / interval / f"symbol={ticker}" / "bars.parquet"
        if args.skip_existing and dest.exists():
            print(f"[{i}/{len(tickers)}] {ticker}: exists, skipped")
            continue
        try:
            table = to_table(ticker, fetch(ticker, interval), pd.Timestamp.now(tz="UTC"), interval)
            if table.num_rows == 0:
                raise RuntimeError("no completed bars")
            write_atomic(table, dest)
            first = pd.Timestamp(table["time_ns"][0].as_py(), unit="ns").date()
            print(f"[{i}/{len(tickers)}] {ticker}: {table.num_rows} bars from {first}")
        except Exception as e:
            failed[ticker] = str(e)
            print(f"[{i}/{len(tickers)}] {ticker}: FAILED ({e})")
        time.sleep(args.delay)

    if failed:
        print(f"\n{len(failed)} failed: {', '.join(failed)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
