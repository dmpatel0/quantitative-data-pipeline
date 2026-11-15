from .events import BarEvent
from .exceptions import EndOfStream
from typing import Union

MarketEvent = Union[BarEvent]