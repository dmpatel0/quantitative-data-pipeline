from .events import BarEvent
from .exceptions import EndOfStream
from .fill import Fill, Order, FixedCostFill
from typing import Union

MarketEvent = Union[BarEvent]