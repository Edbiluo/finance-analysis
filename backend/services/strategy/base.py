"""短线策略基类"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import pandas as pd
from datetime import datetime


class SignalType(Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


@dataclass
class Signal:
    """交易信号"""
    signal_type: SignalType
    stock_code: str
    stock_name: str = ""
    price: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
    strategy_name: str = ""
    confidence: float = 0.0  # 0-1 信号置信度
    reason: str = ""
    # 建议参数
    suggested_take_profit: float = 0.0  # 建议止盈价
    suggested_stop_loss: float = 0.0    # 建议止损价
    suggested_position_pct: float = 0.2  # 建议仓位比例 (默认20%)


class BaseStrategy(ABC):
    """短线策略基类

    设计原则：
    - 高频：月30-50笔（通过多标的轮动实现）
    - 高胜率：>51%
    - 低盈亏比：快进快出，止盈2-3%，止损1.5%
    """

    def __init__(self, name: str, description: str,
                 take_profit_pct: float = 0.025,
                 stop_loss_pct: float = 0.015,
                 position_pct: float = 0.2):
        self.name = name
        self.description = description
        self.take_profit_pct = take_profit_pct  # 默认止盈2.5%
        self.stop_loss_pct = stop_loss_pct      # 默认止损1.5%
        self.position_pct = position_pct         # 默认仓位20%

    @abstractmethod
    def generate_signal(self, df: pd.DataFrame, realtime_data: Optional[dict] = None) -> Signal:
        """生成交易信号

        Args:
            df: 历史K线数据 (columns: date, open, high, low, close, volume, amount)
                最近N天的日线数据，用于计算技术指标
            realtime_data: 实时行情快照 (可选，盯盘模式使用)
                {price, volume, amount, bid1, ask1, ...}

        Returns:
            Signal object
        """
        pass

    @abstractmethod
    def check_exit(self, df: pd.DataFrame, entry_price: float,
                   holding_days: int, realtime_data: Optional[dict] = None) -> Signal:
        """检查是否应该卖出（已持仓时调用）

        Args:
            df: 历史K线数据
            entry_price: 买入价格
            holding_days: 已持有天数
            realtime_data: 实时行情快照

        Returns:
            Signal (SELL or HOLD)
        """
        pass

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算通用技术指标"""
        df = df.copy()
        # MA
        df['ma5'] = df['close'].rolling(5).mean()
        df['ma10'] = df['close'].rolling(10).mean()
        df['ma20'] = df['close'].rolling(20).mean()
        # 成交量MA
        df['vol_ma5'] = df['volume'].rolling(5).mean()
        df['vol_ma10'] = df['volume'].rolling(10).mean()
        # VWAP (日级近似)
        df['vwap'] = (df['amount'] / df['volume']).where(df['volume'] > 0, df['close'])
        # RSI
        delta = df['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss.replace(0, 1e-10)
        df['rsi'] = 100 - (100 / (1 + rs))
        # MACD
        ema12 = df['close'].ewm(span=12).mean()
        ema26 = df['close'].ewm(span=26).mean()
        df['dif'] = ema12 - ema26
        df['dea'] = df['dif'].ewm(span=9).mean()
        df['macd'] = (df['dif'] - df['dea']) * 2
        # 布林带
        df['boll_mid'] = df['close'].rolling(20).mean()
        std = df['close'].rolling(20).std()
        df['boll_upper'] = df['boll_mid'] + 2 * std
        df['boll_lower'] = df['boll_mid'] - 2 * std
        # ATR (Average True Range)
        high_low = df['high'] - df['low']
        high_close = (df['high'] - df['close'].shift(1)).abs()
        low_close = (df['low'] - df['close'].shift(1)).abs()
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        df['atr'] = tr.rolling(14).mean()
        # 涨跌幅
        df['pct_change'] = df['close'].pct_change()
        # 量比
        df['volume_ratio'] = df['volume'] / df['vol_ma5'].replace(0, 1)
        return df

    def get_strategy_info(self) -> dict:
        """返回策略信息（用于前端展示）"""
        return {
            'name': self.name,
            'description': self.description,
            'take_profit_pct': self.take_profit_pct,
            'stop_loss_pct': self.stop_loss_pct,
            'position_pct': self.position_pct,
        }
