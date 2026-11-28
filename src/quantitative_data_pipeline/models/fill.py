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
    created_ts: int
    symbol: str
    side: Side
    qty: float


@dataclass(frozen=True, slots=True)
class Fill:
    ts: int
    fill_id: int
    order_id: int
    symbol: str
    side: Side
    qty: float
    price: float
    ref_price: float
    fee: float


class FillModel(ABC):
    @abstractmethod
    def fill(self, order: Order, event: MarketEvent, fill_id: int) -> Fill | None: ...


class FixedCostFill(FillModel):
    def __init__(self, fee: float = 1.00, slippage_bps: float = 10):
        self._fee = fee
        self._slippage_bps = slippage_bps

    def fill(self, order: Order, event: MarketEvent, fill_id: int) -> Fill:
        price = event.open * (
            1 + (1 if order.side is Side.BUY else -1) * self._slippage_bps * 1e-4
        )

        return Fill(
            event.ts,
            fill_id,
            order.id,
            order.symbol,
            order.side,
            order.qty,
            price,
            event.open,
            self._fee,
        )
