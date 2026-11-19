from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from .events import MarketEvent


class Side(Enum):
    BUY = 1
    SELL = 0


@dataclass(frozen=True, slots=True)
class Order:
    id: int
    symbol: str
    side: Side
    qty: float
    created_ts: int


@dataclass(frozen=True, slots=True)
class Fill:
    order_id: int
    symbol: str
    side: Side
    qty: float
    price: float
    fee: float
    ts: int


class FillModel(ABC):
    @abstractmethod
    def fill(self, order: Order, event: MarketEvent) -> Fill | None: ...


class FixedCostFill(FillModel):
    def __init__(self, fee: float = 1.00, slippage_bps: float = 10):
        self._fee = fee
        self._slippage_bps = slippage_bps

    def fill(self, order: Order, event: MarketEvent):
        price = event.open * (
            1 + (1 if order.side is Side.BUY else -1) * self._slippage_bps * 1e-4
        )
        return Fill(
            order.id, order.symbol, order.side, order.qty, price, self._fee, event.ts
        )
