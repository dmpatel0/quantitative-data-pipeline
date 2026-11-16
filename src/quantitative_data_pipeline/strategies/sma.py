from .base import Strategy, StrategyResponse, Target
from typing import List
from collections import deque
from dataclasses import dataclass
from ..models import MarketEvent
import numpy as np
from loguru import logger

@dataclass
class MovingAverage:
    moving_average: float | None
    cumsum: float 

class SMAMeanReversion(Strategy):

    def __init__(self, config):
        self.subscriptions: List[str] = config.tickers
        self.historical_data: dict[str, deque] = {}
        self.positions: dict[str, float, float] = {}
        self._period: int = config.period
        self._moving_average: MovingAverage = MovingAverage(None, 0)

    def _calculate_moving_average(self, data):
        return np.sum(data) / len(data)

    def on_event(self, event: MarketEvent) -> StrategyResponse:

        debug_len = len(self.historical_data[self.subscriptions[0]]) 
        if len(self.historical_data[self.subscriptions[0]]) < self._period:
            logger.warning(f"{repr(self)} not warmed up. CurLength: {debug_len}")
            return
        else:
            event_data = [self.historical_data[self.subscriptions[0]][-i - 1].close for i in range(self._period)]
            moving_avg = self._calculate_moving_average(event_data)

        return StrategyResponse(signals=(self.subscriptions[0], Target.LONG)) if event.close < moving_avg else StrategyResponse(signals=(self.subscriptions[0], Target.FLAT))

    def __repr__(self):
        return f"{self._period} unit SMA Mean Reversion [{self.subscriptions[0]}]"