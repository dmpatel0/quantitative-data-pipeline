from ..config import PortfolioConfig
from ..strategies import Strategy
from typing import List


class PortfolioManager:

    def __init__(self, config):
        self._config: PortfolioConfig = config
        self._capital: float = 0.0
        self._strategies: List[Strategy] = None

    def setup(self):
        ...

    def on_event(self):
        ...

    def cleanup(self):
        ...