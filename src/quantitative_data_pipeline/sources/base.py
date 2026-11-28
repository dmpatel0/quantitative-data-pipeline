from abc import ABC, abstractmethod

from ..messaging import Channel
from ..models import MarketEvent


class DataSource(ABC):
    input: Channel

    @abstractmethod
    def next(self) -> MarketEvent:
        """Return the next event; raise EndOfStream when there are no more."""

    @abstractmethod
    def open(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...
