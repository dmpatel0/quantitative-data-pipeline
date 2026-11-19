from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from quantitative_data_pipeline.models import BarEvent, EndOfStream
from quantitative_data_pipeline.sources.parquet_data_source import ParquetDataSource

# (symbol, time_ns, open, high, low, close, volume)
Bar = tuple[str, int, float, float, float, float, float]

COLUMNS = ("symbol", "time_ns", "open", "high", "low", "close", "volume")


def make_bar(symbol: str = "AAPL", time_ns: int = 1, close: float = 1.0) -> Bar:
    return (symbol, time_ns, close, close, close, close, 100.0)


def drain(source: ParquetDataSource) -> list:
    """Call next() until the source is exhausted."""
    events = []
    while True:
        try:
            events.append(source.next())
        except EndOfStream:
            return events


@pytest.fixture
def write_parquet(tmp_path: Path) -> Callable[..., Path]:
    """Factory that writes bars to a parquet file and returns its path."""

    def _write(
        bars: Sequence[tuple],
        columns: Sequence[str] = COLUMNS,
        name: str = "bars.parquet",
    ) -> Path:
        table = pa.table(
            {col: [bar[i] for bar in bars] for i, col in enumerate(columns)}
        )
        path = tmp_path / name
        pq.write_table(table, path)
        return path

    return _write


@pytest.fixture
def make_source() -> Iterator[Callable[..., ParquetDataSource]]:
    """Factory for sources that are always closed at teardown."""
    created: list[ParquetDataSource] = []

    def _make(
        path: Path, event_type: type = BarEvent, *, open_: bool = True, **kwargs
    ) -> ParquetDataSource:
        kwargs.setdefault(
            "duration_m", 1e9
        )  # effectively unlimited unless a test sets it
        source = ParquetDataSource(str(path), event_type, **kwargs)
        created.append(source)
        if open_:
            source.open()
        return source

    yield _make

    for source in created:
        source.close()
