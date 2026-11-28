from collections import deque

import numpy as np
from loguru import logger

from ..config import SimpleMovingAverageConfig
from ..models import MarketEvent
from .base import Signal, Strategy, Target


class SMAMeanReversion(Strategy):
    def __init__(self, config: SimpleMovingAverageConfig):
        self.id: int = config.id
        self.subscriptions: list[str] = config.symbols
        self.historical_data: dict[str, deque] = {}
        self._period: int = config.period

    def _calculate_moving_average(self, data: list[float]) -> float:
        return float(np.mean(data))

    def on_event(self, event: MarketEvent) -> list[Signal] | None:
        history = self.historical_data[self.subscriptions[0]]
        if len(history) < self._period:
            logger.warning("{!r} not warmed up. CurLength: {}", self, len(history))
            return None

        event_data = [history[-i - 1].close for i in range(self._period)]
        moving_avg = self._calculate_moving_average(event_data)

        target = Target.LONG if event.close < moving_avg else Target.FLAT
        return [Signal(event.ts, self.id, self.subscriptions[0], target)]

    def __repr__(self) -> str:
        return f"{self._period} unit SMA Mean Reversion [{self.subscriptions[0]}]"
