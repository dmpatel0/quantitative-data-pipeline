from abc import ABC, abstractmethod
from ..strategies import Signal, Target
from .base import Portfolio
from collections import defaultdict
from typing import List


class PositionSizer(ABC):
    @abstractmethod
    def size(self, portfolio: Portfolio, signals: List[Signal]): ...


class EqualWeightSizer(PositionSizer):
    def __init__(self, capital_allocations: dict[int, float]):
        self._capital_allocations: dict[int, float] = capital_allocations

    def size(self, portfolio: Portfolio, signals: List[Signal]) -> dict[str, float]:

        positions: dict[str, float] = defaultdict(float)
        for signal in signals:
            weight = 1.0 if signal.target is Target.LONG else 0.0
            positions[signal.ticker] += (
                weight
                * self._capital_allocations[signal.strategy_id]
                * portfolio.equity
                / portfolio.assets[signal.ticker].last_price
            )

        return {ticker: int(qty // 1) for ticker, qty in positions.items()}
