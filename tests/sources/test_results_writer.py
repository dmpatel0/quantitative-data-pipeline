import pyarrow.parquet as pq
import pytest

from quantitative_data_pipeline.sources.results_writer import ResultsWriter


def test_close_flushes_other_tables_when_one_flush_fails(tmp_path):
    writer = ResultsWriter(tmp_path)
    writer.record("orders", {"order_id": "not-an-int"})  # violates the schema
    writer.record("equity", {"ts": 1, "cash": 1.0, "positions": 0.0, "equity": 1.0})

    with pytest.raises(Exception):  # noqa: B017 - pyarrow conversion error
        writer.close()

    # equity is flushed after the failing orders table; footers are still written
    assert pq.read_table(tmp_path / "equity.parquet").num_rows == 1
    assert pq.read_table(tmp_path / "orders.parquet").num_rows == 0


def test_accepts_str_run_dir(tmp_path):
    writer = ResultsWriter(str(tmp_path))
    writer.close()
    assert (tmp_path / "fills.parquet").is_file()
