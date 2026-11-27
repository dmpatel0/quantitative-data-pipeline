from dataclasses import dataclass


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


# Widen to a union (BarEvent | QuoteEvent | ...) as more event types are added.
MarketEvent = BarEvent
