from contextlib import ExitStack
import pyarrow as pa
import pyarrow.parquet as pq

_SCHEMAS = {
    "orders": pa.schema([
        ("order_id", pa.int64()),
        ("ts_created", pa.int64()),  # epoch ns, UTC
        ("symbol", pa.string()),
        ("side", pa.dictionary(pa.int8(), pa.string())),  # "BUY" / "SELL"
        ("qty", pa.float64()),
    ]),
    "equity": pa.schema([
        ("ts", pa.int64()),
        ("cash", pa.float64()),
        ("positions", pa.float64()),
        ("equity", pa.float64())
    ]),
    "fills": pa.schema([
        ("ts", pa.int64()),  # epoch ns, UTC
        ("fill_id", pa.int64()),
        ("order_id", pa.int64()),
        ("symbol", pa.string()),
        ("side", pa.dictionary(pa.int8(), pa.string())),  # "BUY" / "SELL"
        ("qty", pa.float64()),
        ("price", pa.float64()),
        ("ref_price", pa.float64()),
        ("fee", pa.float64()),
    ]),
    "signals": pa.schema([
        ("ts", pa.int64()),  # epoch ns, UTC
        ("strategy_id", pa.int64()),
        ("symbol", pa.string()),
        ("target", pa.dictionary(pa.int8(), pa.string())),  # "LONG" / "FLAT"
    ]),
}

class ResultsWriter:
    def __init__(self, run_dir, flush_every=5_000):
        self._stack = ExitStack()
        self._writers = {}
        self._buf = {name: [] for name in _SCHEMAS}
        self._flush_every = flush_every
        self._dir = run_dir
        self.counts = {name: 0 for name in _SCHEMAS}  # rows recorded per table
        # Open every writer up front so each table always gets a valid file
        # (schema + footer), even if it never receives a row.
        try:
            for name in _SCHEMAS:
                self._writer(name)
        except BaseException:
            self._stack.close()
            raise

    def _writer(self, name):
        if name not in self._writers:
            self._writers[name] = self._stack.enter_context(
                pq.ParquetWriter(self._dir / f"{name}.parquet", _SCHEMAS[name]))
        return self._writers[name]

    def record(self, name, row: dict):
        buf = self._buf[name]
        buf.append(row)
        self.counts[name] += 1
        if len(buf) >= self._flush_every:
            self._flush(name)

    def _flush(self, name):
        if self._buf[name]:
            self._writer(name).write_table(pa.Table.from_pylist(self._buf[name], schema=_SCHEMAS[name]))
            self._buf[name].clear()

    def close(self):            # call in a finally block, including forced stop
        try:
            for name in self._buf:
                self._flush(name)
        finally:
            self._stack.close()  # always writes the Parquet footers
