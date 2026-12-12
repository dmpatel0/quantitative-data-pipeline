import yfinance as yf
import pandas as pd

_INTERVAL = "1d"

raw = yf.download(["AAPL", "NVDA", "MSFT"], interval=_INTERVAL)

df = (
    raw.stack("Ticker", future_stack=True)  # one row per (time, ticker)
    .rename_axis(index=["time", "symbol"])
    .reset_index()
)

df["time"] = df["time"] + pd.Timedelta(minutes=1)
df["time_ns"] = df["time"].dt.tz_convert("UTC").dt.as_unit("ns").astype("int64")
df = df.drop(columns="time").dropna().set_index(["symbol", "time_ns"])

df.to_parquet(f"../data/{_INTERVAL}")