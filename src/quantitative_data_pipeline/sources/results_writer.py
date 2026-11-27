from contextlib import ExitStack
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

_SCHEMAS = {
    "orders": pa.schema(
        [
            ("order_id", pa.int64()),
            ("ts_created", pa.int64()),  # epoch ns, UTC
            ("symbol", pa.string()),
            ("side", pa.dictionary(pa.int8(), pa.string())),  # "BUY" / "SELL"
            ("qty", pa.float64()),
        ]
    ),
    "equity": pa.schema(
        [
            ("ts", pa.int64()),
            ("cash", pa.float64()),
            ("positions", pa.float64()),
            ("equity", pa.float64()),
        ]
    ),
    "fills": pa.schema(
        [
            ("ts", pa.int64()),  # epoch ns, UTC
            ("fill_id", pa.int64()),
            ("order_id", pa.int64()),
            ("symbol", pa.string()),
            ("side", pa.dictionary(pa.int8(), pa.string())),  # "BUY" / "SELL"
            ("qty", pa.float64()),
            ("price", pa.float64()),
            ("ref_price", pa.float64()),
            ("fee", pa.float64()),
        ]
    ),
    "signals": pa.schema(
        [
            ("ts", pa.int64()),  # epoch ns, UTC
            ("strategy_id", pa.int64()),
            ("symbol", pa.string()),
            ("target", pa.dictionary(pa.int8(), pa.string())),  # "LONG" / "FLAT"
        ]
    ),
}


class ResultsWriter:
    def __init__(self, run_dir: str | Path, flush_every: int = 5_000):
        self._stack = ExitStack()
        self._writers = {}
        self._buf = {name: [] for name in _SCHEMAS}
        self._flush_every = flush_every
        self._dir = Path(run_dir)
        self.counts = {name: 0 for name in _SCHEMAS}  # rows recorded per table
        # Open every writer up front so each table always gets a valid file
        # (schema + footer), even if it never receives a row.
        try:
            for name in _SCHEMAS:
                self._writer(name)
        except BaseException:
            self._stack.close()
            raise

    def _writer(self, name: str) -> pq.ParquetWriter:
        if name not in self._writers:
            self._writers[name] = self._stack.enter_context(
                pq.ParquetWriter(self._dir / f"{name}.parquet", _SCHEMAS[name])
            )
        return self._writers[name]

    def record(self, name: str, row: dict) -> None:
        buf = self._buf[name]
        buf.append(row)
        self.counts[name] += 1
        if len(buf) >= self._flush_every:
            self._flush(name)

    def _flush(self, name: str) -> None:
        if self._buf[name]:
            self._writer(name).write_table(
                pa.Table.from_pylist(self._buf[name], schema=_SCHEMAS[name])
            )
            self._buf[name].clear()

    def close(self) -> None:  # call in a finally block, including forced stop
        errors: list[BaseException] = []
        for name in self._buf:  # one table failing must not drop the others' rows
            try:
                self._flush(name)
            except Exception as exc:  # noqa: BLE001 - re-raised below
                errors.append(exc)
        try:
            self._stack.close()  # always writes the Parquet footers
        finally:
            if errors:
                raise errors[0]
