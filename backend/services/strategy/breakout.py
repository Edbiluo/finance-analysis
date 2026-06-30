"""放量突破策略

核心逻辑：
- 价格突破近N日高点
- 成交量放大（>1.5倍均量）
- 站上MA5/MA10
- 突破当天或次日买入

适合：强势股启动初期
频率：日均0.5-1次信号（多标的扫描）
目标胜率：55-60%
止盈/止损：+2.5% / -1.5%
"""
import pandas as pd
from typing import Optional
from .base import BaseStrategy, Signal, SignalType
from datetime import datetime


class BreakoutStrategy(BaseStrategy):

    def __init__(self, lookback_days: int = 10, volume_threshold: float = 1.5,
                 take_profit_pct: float = 0.025, stop_loss_pct: float = 0.015):
        super().__init__(
            name="放量突破",
            description="价格突破近期高点+放量确认，捕捉强势启动",
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        )
        self.lookback_days = lookback_days
        self.volume_threshold = volume_threshold

    def generate_signal(self, df: pd.DataFrame, realtime_data: Optional[dict] = None) -> Signal:
        df = self.calculate_indicators(df)

        if len(df) < self.lookback_days + 5:
            return Signal(signal_type=SignalType.HOLD, stock_code="")

        latest = df.iloc[-1]
        stock_code = df.attrs.get('stock_code', '') if hasattr(df, 'attrs') else ''
        stock_name = df.attrs.get('stock_name', '') if hasattr(df, 'attrs') else ''

        # 使用实时价格（如果有）
        current_price = realtime_data.get('price', latest['close']) if realtime_data else latest['close']
        current_volume = realtime_data.get('volume', latest['volume']) if realtime_data else latest['volume']

        # 条件1: 突破近N日高点
        recent_high = df['high'].iloc[-(self.lookback_days+1):-1].max()
        breakout = current_price > recent_high

        # 条件2: 放量 (成交量 > N倍均量)
        vol_ma = df['vol_ma5'].iloc[-1]
        volume_surge = current_volume > vol_ma * self.volume_threshold if vol_ma > 0 else False

        # 条件3: 站上MA5和MA10
        above_ma = current_price > latest['ma5'] and current_price > latest['ma10']

        # 条件4: MACD在零轴上方或金叉
        macd_positive = latest['dif'] > latest['dea'] or latest['macd'] > 0

        # 信号评分
        score = sum([breakout, volume_surge, above_ma, macd_positive])
        confidence = score / 4.0

        if score >= 3:  # 至少满足3个条件
            return Signal(
                signal_type=SignalType.BUY,
                stock_code=stock_code,
                stock_name=stock_name,
                price=current_price,
                timestamp=datetime.now(),
                strategy_name=self.name,
                confidence=confidence,
                reason=f"突破{self.lookback_days}日高点{recent_high:.2f}, "
                       f"量比{current_volume/vol_ma:.1f}, "
                       f"{'站上均线' if above_ma else ''}, "
                       f"{'MACD多头' if macd_positive else ''}",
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
            return Signal(
                signal_type=SignalType.SELL,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price, strategy_name=self.name,
                confidence=0.9,
                reason=f"止盈触发: 盈利{pnl_pct*100:.1f}% >= {self.take_profit_pct*100:.1f}%"
            )

        # 止损
        if pnl_pct <= -self.stop_loss_pct:
            return Signal(
                signal_type=SignalType.SELL,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price, strategy_name=self.name,
                confidence=0.95,
                reason=f"止损触发: 亏损{pnl_pct*100:.1f}% <= -{self.stop_loss_pct*100:.1f}%"
            )

        # 跌破MA5 → 卖出
        if current_price < latest['ma5'] and holding_days >= 1:
            return Signal(
                signal_type=SignalType.SELL,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price, strategy_name=self.name,
                confidence=0.7,
                reason=f"跌破MA5({latest['ma5']:.2f}), 持有{holding_days}天"
            )

        # 持有超过3天强制评估
        if holding_days >= 3 and pnl_pct < 0.01:
            return Signal(
                signal_type=SignalType.SELL,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price, strategy_name=self.name,
                confidence=0.6,
                reason=f"持有{holding_days}天未达预期(盈利{pnl_pct*100:.1f}%), 释放仓位"
            )

        return Signal(signal_type=SignalType.HOLD, stock_code=stock_code, stock_name=stock_name)
