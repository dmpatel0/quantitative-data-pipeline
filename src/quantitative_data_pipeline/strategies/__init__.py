from .base import Signal, Strategy, Target
from .sma import SMAMeanReversion

__all__ = ["_STRATEGY_REGISTRY", "SMAMeanReversion", "Signal", "Strategy", "Target"]

_STRATEGY_REGISTRY = {"sma-mean-reversion": SMAMeanReversion}
