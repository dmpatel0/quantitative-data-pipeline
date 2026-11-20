from abc import ABC, abstractmethod
from typing import List
from collections import deque
from dataclasses import dataclass
from enum import Enum


class Strategy(ABC):
    id: int
    subscriptions: List[str]
    historical_data: dict[str, deque]

    @abstractmethod
    def on_event():
        pass


class Target(Enum):
    LONG = 1
    FLAT = 0


@dataclass(frozen=True, slots=True)
class Signal:
    ts: int
    strategy_id: int
    symbol: str
    target: Target
