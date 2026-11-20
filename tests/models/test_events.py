import dataclasses

import pytest

from quantitative_data_pipeline.models import BarEvent


def make_event(**overrides) -> BarEvent:
    fields = {
        "id": 0,
        "ts": 1,
        "symbol": "AAPL",
        "open": 1.0,
        "high": 2.0,
        "low": 0.5,
        "close": 1.5,
        "volume": 10.0,
    }
    return BarEvent(**{**fields, **overrides})


def test_bar_event_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        make_event().close = 2.0


def test_bar_events_with_equal_fields_are_equal():
    assert make_event() == make_event()
    assert make_event() != make_event(id=1)


def test_bar_event_has_no_instance_dict():
    assert not hasattr(make_event(), "__dict__")
