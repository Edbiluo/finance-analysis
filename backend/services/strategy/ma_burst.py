"""均线粘合爆发策略

核心逻辑：
- MA5/MA10/MA20 三线收敛（粘合度<2%）
- 等待方向选择：放量向上突破时买入
- 均线粘合 = 蓄势已久 = 突破后动力强

适合：横盘整理末期的股票
频率：月15-25次
目标胜率：55-62%
止盈/止损：+3% / -2% (粘合后突破幅度通常较大)
"""
import pandas as pd
from typing import Optional
from .base import BaseStrategy, Signal, SignalType
from datetime import datetime


class MABurstStrategy(BaseStrategy):

    def __init__(self, convergence_pct: float = 0.02, volume_threshold: float = 1.5,
                 take_profit_pct: float = 0.03, stop_loss_pct: float = 0.02):
        super().__init__(
            name="均线粘合爆发",
            description="MA5/10/20三线收敛后放量突破，捕捉蓄势后的爆发",
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        )
        self.convergence_pct = convergence_pct
        self.volume_threshold = volume_threshold

    def generate_signal(self, df: pd.DataFrame, realtime_data: Optional[dict] = None) -> Signal:
        df = self.calculate_indicators(df)

        if len(df) < 25:
            return Signal(signal_type=SignalType.HOLD, stock_code="")

        stock_code = df.attrs.get('stock_code', '') if hasattr(df, 'attrs') else ''
        stock_name = df.attrs.get('stock_name', '') if hasattr(df, 'attrs') else ''
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        current_price = realtime_data.get('price', latest['close']) if realtime_data else latest['close']

        # 条件1: 均线粘合 (三线最大偏离度 < convergence_pct)
        ma_values = [latest['ma5'], latest['ma10'], latest['ma20']]
        if any(pd.isna(v) for v in ma_values):
            return Signal(signal_type=SignalType.HOLD, stock_code=stock_code)

        ma_max = max(ma_values)
        ma_min = min(ma_values)
        convergence = (ma_max - ma_min) / ma_min if ma_min > 0 else 1
        ma_converged = convergence < self.convergence_pct

        # 条件2: 之前是粘合状态（看前3天也是粘合的）
        was_converged = True
        for i in range(-4, -1):
            if abs(i) <= len(df):
                row = df.iloc[i]
                vals = [row['ma5'], row['ma10'], row['ma20']]
                if any(pd.isna(v) for v in vals):
                    was_converged = False
                    break
                diff = (max(vals) - min(vals)) / min(vals) if min(vals) > 0 else 1
                if diff > self.convergence_pct * 1.5:
                    was_converged = False
                    break

        # 条件3: 今天放量向上突破
        volume_surge = latest['volume_ratio'] > self.volume_threshold
        price_up = current_price > max(ma_values)
        breakout_up = volume_surge and price_up

        # 条件4: 今天涨幅>1%（确认突破力度）
        today_gain = (current_price - prev['close']) / prev['close'] if prev['close'] > 0 else 0
        strong_move = today_gain > 0.01

        conditions = [ma_converged or was_converged, breakout_up, strong_move]
        # 这个策略要求粘合+突破必须同时满足
        if (ma_converged or was_converged) and breakout_up and strong_move:
            confidence = 0.7 + (0.1 if volume_surge else 0) + (0.1 if latest['macd'] > 0 else 0)
            return Signal(
                signal_type=SignalType.BUY,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price,
                timestamp=datetime.now(),
                strategy_name=self.name,
                confidence=min(confidence, 1.0),
                reason=f"均线粘合度{convergence*100:.1f}%(<{self.convergence_pct*100}%), "
                       f"放量{latest['volume_ratio']:.1f}倍突破, "
                       f"涨幅{today_gain*100:.1f}%",
                suggested_take_profit=current_price * (1 + self.take_profit_pct),
                suggested_stop_loss=current_price * (1 - self.stop_loss_pct),
                suggested_position_pct=self.position_pct,
            )

        return Signal(signal_type=SignalType.HOLD, stock_code=stock_code, stock_name=stock_name)

    def check_exit(self, df: pd.DataFrame, entry_price: float,
                   holding_days: int, realtime_data: Optional[dict] = None) -> Signal:
        df = self.calculate_indicators(df)
        latest = df.iloc[-1]
        stock_code = df.attrs.get('stock_code', '') if hasattr(df, 'attrs') else ''
        stock_name = df.attrs.get('stock_name', '') if hasattr(df, 'attrs') else ''
        current_price = realtime_data.get('price', latest['close']) if realtime_data else latest['close']
        pnl_pct = (current_price - entry_price) / entry_price

        # 止盈
        if pnl_pct >= self.take_profit_pct:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.9,
                         reason=f"止盈: +{pnl_pct*100:.1f}%")

        # 止损
        if pnl_pct <= -self.stop_loss_pct:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.95,
                         reason=f"止损: {pnl_pct*100:.1f}%")

        # 跌回均线粘合区域内（突破失败）
        ma_mid = (latest['ma5'] + latest['ma10'] + latest['ma20']) / 3
        if current_price < ma_mid and holding_days >= 1:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.8,
                         reason=f"跌回均线粘合区，突破失败")

        # 持有超3天
        if holding_days >= 3 and pnl_pct < 0.01:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.6,
                         reason=f"持有{holding_days}天动能不足")

        return Signal(signal_type=SignalType.HOLD, stock_code=stock_code, stock_name=stock_name)
