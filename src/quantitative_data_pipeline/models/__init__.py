from .events import BarEvent, MarketEvent
from .exceptions import EndOfStream
from .fill import Fill, Order, FixedCostFill
from typing import Union

_FILL_MODEL_REGISTRY = {
    "fixed": FixedCostFill
}

_EVENT_REGISTRY = {
    "BarEvent": BarEvent,
}