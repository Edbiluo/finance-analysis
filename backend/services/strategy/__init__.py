from .base import BaseStrategy, Signal, SignalType
from .breakout import BreakoutStrategy
from .momentum import MomentumStrategy
from .vwap import VWAPStrategy
from .ma_burst import MABurstStrategy
from .pullback import PullbackStrategy

STRATEGY_REGISTRY = {
    'breakout': BreakoutStrategy,
    'momentum': MomentumStrategy,
    'vwap': VWAPStrategy,
    'ma_burst': MABurstStrategy,
    'pullback': PullbackStrategy,
}

__all__ = [
    'BaseStrategy', 'Signal', 'SignalType',
    'BreakoutStrategy', 'MomentumStrategy', 'VWAPStrategy',
    'MABurstStrategy', 'PullbackStrategy',
    'STRATEGY_REGISTRY',
]
