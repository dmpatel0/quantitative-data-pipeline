import dataclasses

import pytest
from conftest import COLUMNS, drain, make_bar

from quantitative_data_pipeline.models import BarEvent, EndOfStream


def test_emits_bar_events_with_file_values(write_parquet, make_source):
    path = write_parquet([("AAPL", 10, 1.0, 2.0, 0.5, 1.5, 300.0)])

    (event,) = drain(make_source(path))

    assert event == BarEvent(
        id=0, ts=10, symbol="AAPL", open=1.0, high=2.0, low=0.5, close=1.5, volume=300.0
    )


def test_events_are_ordered_by_timestamp_regardless_of_file_order(
    write_parquet, make_source
):
    path = write_parquet([make_bar(time_ns=t) for t in (3, 1, 2)])

    events = drain(make_source(path))

    assert [e.ts for e in events] == [1, 2, 3]


def test_symbol_breaks_timestamp_ties_deterministically(write_parquet, make_source):
    path = write_parquet(
        [make_bar("MSFT", 1), make_bar("AAPL", 1), make_bar("GOOG", 1)]
    )

    events = drain(make_source(path))

    assert [e.symbol for e in events] == ["AAPL", "GOOG", "MSFT"]


def test_multiple_symbols_are_interleaved_in_time_order(write_parquet, make_source):
    path = write_parquet(
        [
            make_bar("MSFT", 2),
            make_bar("AAPL", 2),
            make_bar("AAPL", 1),
            make_bar("MSFT", 1),
        ]
    )

    events = drain(make_source(path))

    assert [(e.ts, e.symbol) for e in events] == [
        (1, "AAPL"),
        (1, "MSFT"),
        (2, "AAPL"),
        (2, "MSFT"),
    ]


def test_ids_are_sequential_across_symbols(write_parquet, make_source):
    path = write_parquet(
        [make_bar("AAPL", 1), make_bar("MSFT", 1), make_bar("AAPL", 2)]
    )

    events = drain(make_source(path))

    assert [e.id for e in events] == [0, 1, 2]


@pytest.mark.parametrize("batch_size", [1, 2, 3, 5, 100])
def test_output_is_independent_of_batch_size(write_parquet, make_source, batch_size):
    path = write_parquet([make_bar("AAPL", t) for t in range(1, 6)])

    events = drain(make_source(path, batch_size=batch_size))

    assert [e.ts for e in events] == [1, 2, 3, 4, 5]
    assert [e.id for e in events] == [0, 1, 2, 3, 4]


def test_empty_file_is_immediately_exhausted(write_parquet, make_source):
    source = make_source(write_parquet([]))

    with pytest.raises(EndOfStream) as exc_info:
        source.next()

    assert exc_info.value.reason == "file_exhausted"


def test_next_keeps_raising_end_of_stream_once_exhausted(write_parquet, make_source):
    source = make_source(write_parquet([make_bar()]))
    drain(source)

    with pytest.raises(EndOfStream) as exc_info:
        source.next()

    assert exc_info.value.reason == "file_exhausted"


def test_stream_ends_when_duration_limit_is_exceeded(write_parquet, make_source):
    one_minute_ns = 60_000_000_000
    path = write_parquet([make_bar(time_ns=t * one_minute_ns) for t in range(5)])
    source = make_source(path, duration_m=2)

    events = []
    with pytest.raises(EndOfStream) as exc_info:
        while True:
            events.append(source.next())

    assert exc_info.value.reason == "duration_limit_exceeded"
    assert [e.ts // one_minute_ns for e in events] == [0, 1, 2]


def test_column_names_are_case_insensitive(write_parquet, make_source):
    path = write_parquet(
        [("AAPL", 1, 1.0, 1.0, 1.0, 1.0, 1.0)],
        columns=[c.upper() for c in COLUMNS],
    )

    (event,) = drain(make_source(path))

    assert event.symbol == "AAPL"
    assert event.close == 1.0


def test_next_before_open_raises(write_parquet, make_source):
    source = make_source(write_parquet([make_bar()]), open_=False)

    with pytest.raises(RuntimeError, match="before open"):
        source.next()


def test_next_after_close_raises(write_parquet, make_source):
    source = make_source(write_parquet([make_bar()]))
    source.close()

    with pytest.raises(RuntimeError, match="before open"):
        source.next()


def test_close_is_idempotent(write_parquet, make_source):
    source = make_source(write_parquet([make_bar()]))

    source.close()
    source.close()


def test_reopen_restarts_replay_and_resets_ids(write_parquet, make_source):
    source = make_source(write_parquet([make_bar(time_ns=1), make_bar(time_ns=2)]))
    first = drain(source)

    source.close()
    source.open()
    second = drain(source)

    assert first == second


def test_replay_is_deterministic_across_instances(write_parquet, make_source):
    path = write_parquet(
        [make_bar("MSFT", 1), make_bar("AAPL", 1), make_bar("AAPL", 2)]
    )

    assert drain(make_source(path)) == drain(make_source(path))


def test_missing_file_fails_on_open(tmp_path, make_source):
    source = make_source(tmp_path / "missing.parquet", open_=False)

    with pytest.raises(Exception, match="missing.parquet"):
        source.open()


def test_missing_required_column_fails_on_open(write_parquet, make_source):
    columns = [c for c in COLUMNS if c != "symbol"]
    path = write_parquet([(1, 1.0, 1.0, 1.0, 1.0, 1.0)], columns=columns)
    source = make_source(path, open_=False)

    with pytest.raises(Exception, match="(?i)symbol"):
        source.open()


def test_filename_with_quote_is_not_interpreted_as_sql(write_parquet, make_source):
    path = write_parquet([make_bar()], name="it's.parquet")

    assert len(drain(make_source(path))) == 1


def test_emitted_events_are_immutable(write_parquet, make_source):
    (event,) = drain(make_source(write_parquet([make_bar()])))

    with pytest.raises(dataclasses.FrozenInstanceError):
        event.close = 99.0


# --- generic event types -------------------------------------------------------


@dataclasses.dataclass(frozen=True, slots=True)
class QuoteEvent:
    id: int
    ts: int
    symbol: str
    bid: float
    ask: float


@dataclasses.dataclass(frozen=True, slots=True)
class TickEvent:  # no symbol field: single-instrument feed
    id: int
    ts: int
    price: float


def test_reads_the_schema_of_the_given_event_type(write_parquet, make_source):
    path = write_parquet(
        [("AAPL", 5, 99.5, 99.6)], columns=["symbol", "time_ns", "bid", "ask"]
    )

    (event,) = drain(make_source(path, QuoteEvent))

    assert event == QuoteEvent(id=0, ts=5, symbol="AAPL", bid=99.5, ask=99.6)


def test_extra_file_columns_are_ignored(write_parquet, make_source):
    # file has bar columns, but the source is asked only for quotes' fields
    path = write_parquet(
        [("AAPL", 1, 1.0, 1.0, 1.0, 1.0, 1.0, 98.0, 99.0)],
        columns=[*COLUMNS, "bid", "ask"],
    )

    (event,) = drain(make_source(path, QuoteEvent))

    assert isinstance(event, QuoteEvent)


def test_event_type_without_symbol_orders_by_time_then_file_position(
    write_parquet, make_source
):
    path = write_parquet(
        [(2, 20.0), (1, 10.0), (1, 11.0), (1, 12.0)], columns=["time_ns", "price"]
    )

    events = drain(make_source(path, TickEvent))

    assert [(e.ts, e.price) for e in events] == [
        (1, 10.0),
        (1, 11.0),
        (1, 12.0),
        (2, 20.0),
    ]


def test_event_type_must_be_a_dataclass(write_parquet):
    from quantitative_data_pipeline.sources.parquet_data_source import ParquetDataSource

    with pytest.raises(TypeError, match="dataclass"):
        ParquetDataSource("x.parquet", dict, duration_m=1)


def test_event_type_must_define_id_and_ts():
    from quantitative_data_pipeline.sources.parquet_data_source import ParquetDataSource

    @dataclasses.dataclass
    class NoIdEvent:
        ts: int

    with pytest.raises(TypeError, match="id"):
        ParquetDataSource("x.parquet", NoIdEvent, duration_m=1)


def test_file_missing_a_field_of_the_event_type_fails_on_open(
    write_parquet, make_source
):
    path = write_parquet([(1, 1.0)], columns=["time_ns", "bid"])
    source = make_source(path, QuoteEvent, open_=False)

    with pytest.raises(Exception, match="(?i)symbol|ask"):
        source.open()
