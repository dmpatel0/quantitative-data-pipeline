from .base import Strategy
from .sma import SMAMeanReversion

_STRATEGY_REGISTRY = {"sma-mean-reversion": SMAMeanReversion}