"""动量跟随策略

核心逻辑：
- 连续N天上涨（或连续放量）
- 涨幅加速（今日涨幅 > 昨日涨幅）
- RSI未超买（<75）
- 追涨买入，动量衰减时卖出

适合：趋势加速阶段
频率：日均1-2次信号
目标胜率：52-58%
止盈/止损：+2% / -1.5%
"""
import pandas as pd
from typing import Optional
from .base import BaseStrategy, Signal, SignalType
from datetime import datetime


class MomentumStrategy(BaseStrategy):

    def __init__(self, consecutive_days: int = 3, rsi_upper: float = 75,
                 take_profit_pct: float = 0.02, stop_loss_pct: float = 0.015):
        super().__init__(
            name="动量跟随",
            description="追踪连续放量上涨的动量股，动量衰减时退出",
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        )
        self.consecutive_days = consecutive_days
        self.rsi_upper = rsi_upper

    def generate_signal(self, df: pd.DataFrame, realtime_data: Optional[dict] = None) -> Signal:
        df = self.calculate_indicators(df)

        if len(df) < 30:
            return Signal(signal_type=SignalType.HOLD, stock_code="")

        stock_code = df.attrs.get('stock_code', '') if hasattr(df, 'attrs') else ''
        stock_name = df.attrs.get('stock_name', '') if hasattr(df, 'attrs') else ''
        latest = df.iloc[-1]
        current_price = realtime_data.get('price', latest['close']) if realtime_data else latest['close']

        # 条件1: 连续N天上涨
        recent = df.tail(self.consecutive_days + 1)
        consecutive_up = all(recent['pct_change'].iloc[1:] > 0)

        # 条件2: 涨幅加速（最近涨幅 > 前一天）
        accelerating = False
        if len(df) >= 3:
            accelerating = df['pct_change'].iloc[-1] > df['pct_change'].iloc[-2] > 0

        # 条件3: 放量（量比>1.2）
        volume_up = latest['volume_ratio'] > 1.2

        # 条件4: RSI未超买
        rsi_ok = latest['rsi'] < self.rsi_upper

        # 条件5: 站上MA5
        above_ma5 = current_price > latest['ma5']

        # 评分
        conditions = [consecutive_up, accelerating, volume_up, rsi_ok, above_ma5]
        score = sum(conditions)
        confidence = score / 5.0

        if score >= 4:  # 至少4个条件满足
            return Signal(
                signal_type=SignalType.BUY,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price,
                timestamp=datetime.now(),
                strategy_name=self.name,
                confidence=confidence,
                reason=f"连涨{self.consecutive_days}天, "
                       f"{'加速' if accelerating else '匀速'}, "
                       f"量比{latest['volume_ratio']:.1f}, "
                       f"RSI={latest['rsi']:.0f}",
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

        # 动量衰减：今日下跌或量能萎缩
        momentum_fade = latest['pct_change'] < 0 or latest['volume_ratio'] < 0.7
        if momentum_fade and holding_days >= 1:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.7,
                         reason=f"动量衰减: 涨幅{latest['pct_change']*100:.1f}%, 量比{latest['volume_ratio']:.1f}")

        # RSI超买
        if latest['rsi'] > 80 and holding_days >= 1:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.75,
                         reason=f"RSI超买: {latest['rsi']:.0f}")

        return Signal(signal_type=SignalType.HOLD, stock_code=stock_code, stock_name=stock_name)
