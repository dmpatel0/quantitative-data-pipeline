from ..config import PortfolioConfig
from ..strategies import Strategy, _STRATEGY_REGISTRY, Signal, Target
from ..models import MarketEvent, Order, Fill, Side, FillModel
from typing import List
from collections import deque, defaultdict
from dataclasses import dataclass, field
from loguru import logger
from .base import Portfolio, Asset
from .sizing import PositionSizer


class PortfolioManager:
    def __init__(self, config, fill_model: FillModel, position_sizer: PositionSizer):
        self._config: PortfolioConfig = config
        self._fill_model = fill_model()
        self._position_sizer = position_sizer(self._config.capital_allocations)

        self._portfolio: Portfolio = Portfolio(capital=self._config.starting_capital)

        self._subscribed_tickers: set[str] = set()
        self._strategies: List[Strategy] = []

        self._market_data: dict[str, deque] = {}

        self._order_id_counter = 0

    def setup(self):

        # Create strategy classes #
        for strategy_cfg in self._config.strategies:
            for ticker in strategy_cfg.tickers:
                self._subscribed_tickers.add(ticker)

            strategy_cls = _STRATEGY_REGISTRY[strategy_cfg.name]

            self._strategies.append(strategy_cls(strategy_cfg))

            logger.info(f"Created {self._strategies[-1]}")

        for ticker in self._subscribed_tickers:
            self._market_data[ticker] = deque(maxlen=self._config.events_buffer_maxlen)

        for strategy in self._strategies:
            for ticker in strategy.subscriptions:
                strategy.historical_data[ticker] = self._market_data[ticker]

        logger.info(f"Successfully")

    def on_event(self, event: MarketEvent):
        logger.debug(
            f"[ EVENT ] {event.symbol} ts={event.ts} close={event.close} | "
            f"capital={self._portfolio.capital:.2f}"
        )

        # Fill previous
        if event.symbol in self._portfolio.pending_orders:
            # TODO Only in V1 where you either have 0 or 1 order.
            pending: Order = self._portfolio.pending_orders[event.symbol].pop(0)
            logger.info(f"[ PENDING ORDER ] Filling {pending} against {event.symbol} bar")

            final_order: Fill = self._fill_model.fill(pending, event)
            logger.debug(f"[ FILL MODEL ] Produced {final_order}")

            if final_order.side == Side.SELL:
                if final_order.qty == 0: # Target == FLAT
                    held_qty = self._portfolio.assets[event.symbol].qty
                    total_price = held_qty * final_order.price
                    capital_before = self._portfolio.capital

                    self._portfolio.assets[event.symbol].qty = 0
                    self._portfolio.capital += total_price
                    logger.info(
                        f"[ SOLD - FLAT ] {event.symbol}: closed {held_qty} @ {final_order.price} "
                        f"= +{total_price:.2f} | capital {capital_before:.2f} -> {self._portfolio.capital:.2f}"
                    )
                else:
                    total_price = final_order.qty * final_order.price
                    capital_before = self._portfolio.capital

                    self._portfolio.assets[event.symbol].qty -= final_order.qty
                    self._portfolio.capital += total_price
                    logger.info(
                        f"[ SOLD ] {event.symbol}: {final_order.qty} @ {final_order.price} "
                        f"= +{total_price:.2f} | capital {capital_before:.2f} -> {self._portfolio.capital:.2f} "
                        f"| position now {self._portfolio.assets[event.symbol].qty}"
                    )
            else:
                total_price = final_order.qty * final_order.price

                if self._portfolio.capital >= total_price:
                    capital_before = self._portfolio.capital

                    self._portfolio.assets[event.symbol].qty += final_order.qty
                    self._portfolio.capital -= total_price
                    logger.info(
                        f"[ BOUGHT ] {event.symbol}: {final_order.qty} @ {final_order.price} "
                        f"= -{total_price:.2f} | capital {capital_before:.2f} -> {self._portfolio.capital:.2f} "
                        f"| position now {self._portfolio.assets[event.symbol].qty}"
                    )
                else:
                    logger.warning(f"[ INSUFFICIENT FUNDS ] Rejected Fill: {final_order}. Available funds: {self._portfolio.capital}")
        else:
            logger.trace(f"[ NO PENDING ORDER ] {event.symbol}")

        signals: List[Signal] = []

        # Only process if any strategy is subscribed to this ticker
        if event.symbol in self._subscribed_tickers:
            self._market_data[event.symbol].append(event)
            if event.symbol not in self._portfolio.assets:
                self._portfolio.assets[event.symbol] = Asset(ticker=event.symbol, last_price=event.close, qty=0)
                logger.info(f"[ NEW ASSET ] Tracking {event.symbol} @ {event.close}")
            else:
                self._portfolio.assets[event.symbol].last_price = event.close
            logger.debug(
                f"[ PORTFOLIO ] capital={self._portfolio.capital:.2f} equity={self._portfolio.equity:.2f} "
                f"holdings={ {t: a.qty for t, a in self._portfolio.assets.items()} }"
            )

            for strategy in self._strategies:
                response: List[Signal] | None = strategy.on_event(event)
                if response is None:
                    continue
                else:
                    signals.extend(response)
                    logger.info(f"[ SIGNAL ] {repr(strategy)} -> {response}")

                logger.trace(f"Response from {repr(strategy)}: {response}")

        positions: dict[str, int] = self._position_sizer.size(self._portfolio, signals)

        logger.debug(f"Received the following sized positions: {positions}")

        for ticker, qty in positions.items():
            order = Order(
                id=self._order_id_counter,
                symbol=ticker,
                side=Side.BUY if qty > 0 else Side.SELL,
                qty=qty,
                created_ts=event.ts,
            )
            self._portfolio.pending_orders[ticker].append(order)
            self._order_id_counter += 1
            logger.info(f"[ ORDER QUEUED ] {order.side.name} {qty} {ticker} (fills on next bar): {order}")


    def print_results(self):

        logger.info(f"\nFinal Portfolio Status:\n{repr(self._portfolio)}")


    def cleanup(self):

        self.print_results()

