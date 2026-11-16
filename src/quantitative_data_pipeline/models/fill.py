from abc import ABC, abstractmethod
from .events import MarketEvent
from dataclasses import dataclass
from enum import Enum

class Side(Enum):
    Buy = 1
    Sell = 0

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
    def fill(self, order: Order, event: MarketEvent) -> Fill | None:
        ...

class FixedCostFill(FillModel):
    def __init__(self, fee: float, slippage_bps: float):
        self._fee = fee
        self._slippage_bps = slippage_bps

    def fill(self, order: Order, event: MarketEvent):
        price = event.open * (1 + (1 if order.Side is Side.Buy else -1) * self._slippage_bps * 1e-4)
        return Fill(order.id, order.symbol, order.side, order.qty, price, self._fee, event.ts)


