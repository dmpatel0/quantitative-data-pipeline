from ..config import PortfolioConfig
from ..strategies import Strategy, _STRATEGY_REGISTRY, StrategyResponse
from ..models import MarketEvent, Order, Fill
from typing import List
from collections import deque, defaultdict
from dataclasses import dataclass, field
from loguru import logger

class PortfolioManager:

    def __init__(self, config, fill_model, position_sizer):
        self._config: PortfolioConfig = config
        self._capital: float = 0.0

        self._fill_model = fill_model
        self._position_sizer = position_sizer
        self._positions: dict[str, float, float] = None
        self._pending_orders: List[Order] = []

        self._subscribed_tickers: set[str] = set()
        self._strategies: List[Strategy] = []
        self._market_data: dict[str, deque] = {}

    def setup(self):

        # Allocate starting capital #
        self._capital = self._config.starting_capital

        # Create strategy classes #
        for strategy_cfg in self._config.strategies:

            for ticker in strategy_cfg.tickers:
                self._subscribed_tickers.add(ticker)

            strategy_cls = _STRATEGY_REGISTRY[strategy_cfg.id]
            self._strategies.append(strategy_cls(
                strategy_cfg
            ))

            logger.info(f"Created {self._strategies[-1]}")

        for ticker in self._subscribed_tickers:
            self._market_data[ticker] = deque(maxlen=self._config.events_buffer_maxlen)

        for strategy in self._strategies:
            for ticker in strategy.subscriptions:
                strategy.historical_data[ticker] = self._market_data[ticker]

        logger.info(f"Successfully")

    def on_event(self, event: MarketEvent):

        if event.symbol in self._subscribed_tickers:
            self._market_data[event.symbol].append(event)

        signals = []
        for strategy in self._strategies:
            response = strategy.on_event(event)

            if response is None:
                continue
            else:
                signals.append(response)

            logger.trace(f"Response from {repr(strategy)}: {response}")

        orders: List[Order] = self.position_sizer.size(...)

    def _size_position(self, strategy_response: StrategyResponse) -> List[Order]:

        for request in strategy_response.signals:
            symbol, action = request


        

        
    def cleanup(self):
        ...