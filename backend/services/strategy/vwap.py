"""VWAP回归策略

核心逻辑：
- 当价格跌至VWAP下方一定幅度（但不过远），视为超卖
- 当成交量确认企稳（缩量止跌），买入
- 目标回归VWAP上方
- 适合震荡市，围绕VWAP做均值回归

适合：震荡股、大盘股
频率：日均1-2次
目标胜率：58-65%
止盈/止损：+2% / -1.5%
"""
import pandas as pd
from typing import Optional
from .base import BaseStrategy, Signal, SignalType
from datetime import datetime


class VWAPStrategy(BaseStrategy):

    def __init__(self, deviation_pct: float = 0.02, take_profit_pct: float = 0.02,
                 stop_loss_pct: float = 0.015):
        super().__init__(
            name="VWAP回归",
            description="价格偏离VWAP后的均值回归交易，适合震荡市",
            take_profit_pct=take_profit_pct,
            stop_loss_pct=stop_loss_pct,
        )
        self.deviation_pct = deviation_pct  # 偏离VWAP的触发阈值

    def generate_signal(self, df: pd.DataFrame, realtime_data: Optional[dict] = None) -> Signal:
        df = self.calculate_indicators(df)

        if len(df) < 20:
            return Signal(signal_type=SignalType.HOLD, stock_code="")

        stock_code = df.attrs.get('stock_code', '') if hasattr(df, 'attrs') else ''
        stock_name = df.attrs.get('stock_name', '') if hasattr(df, 'attrs') else ''
        latest = df.iloc[-1]
        current_price = realtime_data.get('price', latest['close']) if realtime_data else latest['close']

        # 计算5日VWAP
        recent_5d = df.tail(5)
        vwap_5d = (recent_5d['amount'].sum() / recent_5d['volume'].sum()) if recent_5d['volume'].sum() > 0 else current_price

        # 偏离度
        deviation = (current_price - vwap_5d) / vwap_5d

        # 条件1: 价格低于VWAP一定幅度（超卖区间）
        oversold = -0.05 < deviation < -self.deviation_pct

        # 条件2: 缩量企稳（今日量 < 昨日量，说明卖压减弱）
        volume_shrink = latest['volume'] < df['volume'].iloc[-2] if len(df) >= 2 else False

        # 条件3: RSI超卖区间（30-45）
        rsi_oversold = 25 < latest['rsi'] < 45

        # 条件4: 未跌破布林下轨（如果跌破说明趋势可能转空）
        above_boll_lower = current_price > latest['boll_lower'] if pd.notna(latest.get('boll_lower')) else True

        # 条件5: 收盘价在MA20附近或上方（中期趋势未破）
        near_ma20 = current_price > latest['ma20'] * 0.97 if pd.notna(latest.get('ma20')) else True

        conditions = [oversold, volume_shrink, rsi_oversold, above_boll_lower, near_ma20]
        score = sum(conditions)
        confidence = score / 5.0

        if score >= 3:
            return Signal(
                signal_type=SignalType.BUY,
                stock_code=stock_code, stock_name=stock_name,
                price=current_price,
                timestamp=datetime.now(),
                strategy_name=self.name,
                confidence=confidence,
                reason=f"偏离VWAP {deviation*100:.1f}%, "
                       f"{'缩量' if volume_shrink else '未缩量'}, "
                       f"RSI={latest['rsi']:.0f}, "
                       f"{'布林内' if above_boll_lower else ''}",
                suggested_take_profit=vwap_5d * 1.005,  # 回归VWAP上方0.5%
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
                         reason=f"止盈: +{pnl_pct*100:.1f}% (已回归VWAP上方)")

        # 止损
        if pnl_pct <= -self.stop_loss_pct:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.95,
                         reason=f"止损: {pnl_pct*100:.1f}%")

        # 回到VWAP上方 → 止盈
        recent_5d = df.tail(5)
        vwap_5d = recent_5d['amount'].sum() / recent_5d['volume'].sum() if recent_5d['volume'].sum() > 0 else current_price
        if current_price > vwap_5d and pnl_pct > 0.005:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.8,
                         reason=f"回归VWAP上方, 盈利{pnl_pct*100:.1f}%")

        # 持有超过3天
        if holding_days >= 3 and pnl_pct < 0.005:
            return Signal(signal_type=SignalType.SELL, stock_code=stock_code, stock_name=stock_name,
                         price=current_price, strategy_name=self.name, confidence=0.6,
                         reason=f"持有{holding_days}天未回归VWAP")

        return Signal(signal_type=SignalType.HOLD, stock_code=stock_code, stock_name=stock_name)
