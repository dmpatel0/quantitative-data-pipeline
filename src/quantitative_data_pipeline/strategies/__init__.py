from .base import Strategy, StrategyResponse
from .sma import SMAMeanReversion

_STRATEGY_REGISTRY = {"sma-mean-reversion": SMAMeanReversion}