"""Discover run directories under logs/ and load their artifacts."""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

TABLES = ("equity", "fills", "orders", "signals")


@dataclass(frozen=True)
class RunArtifacts:
    run_dir: Path
    run_info: dict  # parsed run.json
    equity: pd.DataFrame
    fills: pd.DataFrame
    orders: pd.DataFrame
    signals: pd.DataFrame

    @property
    def run_id(self) -> str:
        return self.run_info.get("run_id", self.run_dir.name)


def list_runs(logs_root: str | Path = "logs") -> list[Path]:
    """Completed runs (those with a run.json), newest first.

    Run ids are YYYYMMDD_HHMMSS_<hex>, so name order is time order. Name order
    is used instead of mtime because copying or syncing logs/ rewrites mtimes.
    Directories without run.json are runs still in progress, or ones that
    crashed before writing it.
    """
    root = Path(logs_root)
    if not root.is_dir():
        return []
    runs = (p for p in root.iterdir() if p.is_dir() and (p / "run.json").is_file())
    return sorted(runs, key=lambda p: p.name, reverse=True)


def find_latest_run(logs_root: str | Path = "logs") -> Path:
    runs = list_runs(logs_root)
    if not runs:
        raise FileNotFoundError(
            f"No completed runs (with a run.json) under {logs_root}"
        )
    return runs[0]


def _read_table(path: Path) -> pd.DataFrame:
    if not path.is_file():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    for col in df.select_dtypes("category").columns:  # dictionary-encoded BUY/SELL etc.
        df[col] = df[col].astype(str)
    return df


def load_run(run_dir: str | Path) -> RunArtifacts:
    run_dir = Path(run_dir)
    run_json = run_dir / "run.json"
    if not run_json.is_file():
        raise FileNotFoundError(f"{run_dir} has no run.json")
    with open(run_json, encoding="utf-8") as f:
        run_info = json.load(f)
    tables = {name: _read_table(run_dir / f"{name}.parquet") for name in TABLES}
    return RunArtifacts(run_dir=run_dir, run_info=run_info, **tables)
