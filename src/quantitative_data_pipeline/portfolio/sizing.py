from abc import ABC, abstractmethod
from collections import defaultdict

from ..strategies import Signal, Target
from .base import Portfolio


class PositionSizer(ABC):
    @abstractmethod
    def size(self, portfolio: Portfolio, signals: list[Signal]) -> dict[str, int]:
        """Target share count per symbol that appears in `signals`."""


class EqualWeightSizer(PositionSizer):
    def __init__(self, capital_allocations: dict[int, float]):
        self._capital_allocations: dict[int, float] = capital_allocations

    def size(self, portfolio: Portfolio, signals: list[Signal]) -> dict[str, int]:
        positions: dict[str, float] = defaultdict(float)
        for signal in signals:
            weight = 1.0 if signal.target is Target.LONG else 0.0
            positions[signal.symbol] += (
                weight
                * self._capital_allocations[signal.strategy_id]
                * portfolio.equity
                / portfolio.assets[signal.symbol].last_price
            )

        return {symbol: int(qty // 1) for symbol, qty in positions.items()}
