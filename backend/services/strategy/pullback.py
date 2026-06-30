"""强势回踩支撑策略

核心逻辑：
- 近期有过一波上涨（涨幅>5%）
- 回调到关键支撑位（MA10/MA20/前低）
- 缩量回调（量能萎缩）
- 出现止跌信号（下影线/十字星/小阳线）

适合：强势股的第一次回调
频率：月15-20次
目标胜率：55-62%
止盈/止损：+2.5% / -1.5%
"""
import pandas as pd
from typing import Optional
from .base import BaseStrategy, Signal, SignalType
from datetime import datetime


class PullbackStrategy(BaseStrategy):

    def __init__(self, rally_pct: float = 0.05, take_profit_pct: float = 0.025,
                 stop_loss_pct: float = 0.015):
        super().__init__(
            name="强势回踩",
            description="强势股首次缩量回调至支撑位买入，博弈二次上攻",
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        )
        self.rally_pct = rally_pct  # 前期上涨幅度要求

    def generate_signal(self, df: pd.DataFrame, realtime_data: Optional[dict] = None) -> Signal:
        df = self.calculate_indicators(df)

        if len(df) < 30:
            return Signal(signal_type=SignalType.HOLD, stock_code="")

        stock_code = df.attrs.get('stock_code', '') if hasattr(df, 'attrs') else ''
        stock_name = df.attrs.get('stock_name', '') if hasattr(df, 'attrs') else ''
        latest = df.iloc[-1]
        current_price = realtime_data.get('price', latest['close']) if realtime_data else latest['close']

        # 条件1: 近10-20天有过一波上涨 (寻找近期高点和起涨点)
        recent_20 = df.tail(20)
        recent_high = recent_20['high'].max()
        recent_low = recent_20['low'].min()
        rally_magnitude = (recent_high - recent_low) / recent_low if recent_low > 0 else 0
        had_rally = rally_magnitude > self.rally_pct

        # 条件2: 当前正在回调（从高点回落）
        pullback_from_high = (recent_high - current_price) / recent_high if recent_high > 0 else 0
        is_pulling_back = 0.02 < pullback_from_high < 0.08  # 回调2-8%

        # 条件3: 接近支撑位 (MA10或MA20)
        near_ma10 = abs(current_price - latest['ma10']) / latest['ma10'] < 0.015 if pd.notna(latest.get('ma10')) else False
        near_ma20 = abs(current_price - latest['ma20']) / latest['ma20'] < 0.015 if pd.notna(latest.get('ma20')) else False
        near_support = near_ma10 or near_ma20

        # 条件4: 缩量回调
        volume_shrink = latest['volume_ratio'] < 0.8

        # 条件5: 止跌形态（下影线、十字星、或小阳线）
        body = abs(latest['close'] - latest['open'])
        lower_shadow = min(latest['open'], latest['close']) - latest['low']
        upper_shadow = latest['high'] - max(latest['open'], latest['close'])
        total_range = latest['high'] - latest['low'] if latest['high'] > latest['low'] else 0.01

        # 下影线占比>50% 或 实体很小(十字星)
        has_support_candle = (lower_shadow / total_range > 0.5) or (body / total_range < 0.3)
        # 或者今天收小阳
        small_positive = 0 < (latest['close'] - latest['open']) / latest['open'] < 0.01
        stop_signal = has_support_candle or small_positive

        conditions = [had_rally, is_pulling_back, near_support, volume_shrink, stop_signal]
        score = sum(conditions)
        confidence = score / 5.0

        if score >= 3 and had_rally:  # 前期上涨是必要条件
            support_level = latest['ma10'] if near_ma10 else latest['ma20']
            return Signal(
                signal_type=SignalType.BUY,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price,
                timestamp=datetime.now(),
                strategy_name=self.name,
                confidence=confidence,
                reason=f"前期涨幅{rally_magnitude*100:.1f}%, "
                       f"回调{pullback_from_high*100:.1f}%, "
                       f"{'接近MA10' if near_ma10 else '接近MA20'}, "
                       f"{'缩量' if volume_shrink else ''}, "
                       f"{'止跌形态' if stop_signal else ''}",
                suggested_take_profit=current_price * (1 + self.take_profit_pct),
                suggested_stop_loss=support_level * 0.98 if pd.notna(support_level) else current_price * (1 - self.stop_loss_pct),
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

        # 跌破MA20（支撑失败）
        if current_price < latest['ma20'] * 0.98 and holding_days >= 1:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.85,
                         reason=f"跌破MA20支撑({latest['ma20']:.2f})")

        # 放量下跌（主力出逃）
        if latest['pct_change'] < -0.02 and latest['volume_ratio'] > 1.5 and holding_days >= 1:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.8,
                         reason=f"放量下跌: {latest['pct_change']*100:.1f}%, 量比{latest['volume_ratio']:.1f}")

        # 持有超3天
        if holding_days >= 3 and pnl_pct < 0.01:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.6,
                         reason=f"持有{holding_days}天未启动二次上攻")

        return Signal(signal_type=SignalType.HOLD, stock_code=stock_code, stock_name=stock_name)
