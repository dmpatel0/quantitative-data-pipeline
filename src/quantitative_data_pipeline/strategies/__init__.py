from .base import Strategy, Signal, Target
from .sma import SMAMeanReversion

_STRATEGY_REGISTRY = {"sma-mean-reversion": SMAMeanReversion}
