from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from enum import Enum

from ..models import MarketEvent


class Target(Enum):
    LONG = 1
    FLAT = 0


@dataclass(frozen=True, slots=True)
class Signal:
    ts: int
    strategy_id: int
    symbol: str
    target: Target


class Strategy(ABC):
    id: int
    subscriptions: list[str]
    historical_data: dict[str, deque]

    @abstractmethod
    def on_event(self, event: MarketEvent) -> list[Signal] | None:
        """Return signals for this event, or None if there is nothing to say."""
