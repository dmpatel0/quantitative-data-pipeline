from abc import ABC, abstractmethod
from ..models import MarketEvent
from ..messaging import Channel

class DataSource(ABC):
    input: Channel
    
    @abstractmethod
    def next() -> MarketEvent:
        pass

    @abstractmethod
    def open():
        pass

    @abstractmethod
    def close():
        pass

