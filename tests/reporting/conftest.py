import json
from collections.abc import Callable
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from quantitative_data_pipeline.sources.results_writer import ResultsWriter

T0 = 1_700_000_000_000_000_000  # epoch ns
MINUTE = 60 * 10**9

# (equity per bar); one bar per minute starting at T0
DEFAULT_EQUITY = [1000.0, 1010.0, 990.0, 1005.0, 1050.0]


def make_bars(
    path: Path, closes=(100.0, 101.0, 99.0, 102.0, 105.0), symbol="AAPL"
) -> Path:
    table = pa.table(
        {
            "symbol": [symbol] * len(closes),
            "time_ns": [T0 + i * MINUTE for i in range(len(closes))],
            "open": list(closes),
            "high": list(closes),
            "low": list(closes),
            "close": list(closes),
            "volume": [1.0] * len(closes),
        }
    )
    pq.write_table(table, path)
    return path


@pytest.fixture
def bars_file(tmp_path: Path) -> Path:
    return make_bars(tmp_path / "bars.parquet")


@pytest.fixture
def make_run(tmp_path: Path) -> Callable[..., Path]:
    """Write a run dir with the real ResultsWriter schemas, then run.json."""

    def _make(
        name: str = "20261121_100000_aaaaaaaa",
        *,
        equity=DEFAULT_EQUITY,
        fills: int = 2,
        exit_code: int = 0,
        data_file: Path | None = None,
        write_run_json: bool = True,
    ) -> Path:
        run_dir = tmp_path / "logs" / name
        run_dir.mkdir(parents=True)
        writer = ResultsWriter(run_dir)
        for i, eq in enumerate(equity):
            writer.record(
                "equity",
                {"ts": T0 + i * MINUTE, "cash": eq, "positions": 0.0, "equity": eq},
            )
        for i in range(fills):
            writer.record(
                "fills",
                {
                    "ts": T0 + i * MINUTE,
                    "fill_id": i,
                    "order_id": i,
                    "symbol": "AAPL",
                    "side": "BUY" if i % 2 == 0 else "SELL",
                    "qty": 1.0,
                    "price": 100.0,
                    "ref_price": 100.0,
                    "fee": 1.0,
                },
            )
        writer.close()
        if write_run_json:
            info = {
                "run_id": name,
                "started_at": "2026-11-21T10:00:00+00:00",
                "finished_at": "2026-11-21T10:01:00+00:00",
                "exit_code": exit_code,
                "git_commit": "abcdef0123456789",
                "data_file": {"path": str(data_file), "row_count": 5}
                if data_file
                else None,
                "config": {
                    "portfolio_config": {"strategies": [{"id": 1, "symbols": ["AAPL"]}]}
                },
            }
            (run_dir / "run.json").write_text(json.dumps(info), encoding="utf-8")
        return run_dir

    return _make
