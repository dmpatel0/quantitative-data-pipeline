from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True, slots=True)
class BarEvent:
    id: int
    ts: int
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float


MarketEvent = Union[BarEvent]
