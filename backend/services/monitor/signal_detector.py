"""
信号检测器 - 对应 quant_rules.md 第3部分综合买卖信号判定
要求至少2组指标共振才触发
"""
from dataclasses import dataclass
from typing import Optional
import pandas as pd
from loguru import logger

from backend.services.analysis.technical import TechnicalAnalyzer, Signal


@dataclass
class TradeSignal:
    ts_code: str
    signal: Signal
    confidence: str     # 高/中/低
    triggers: list[str]
    current_price: float
    support: Optional[float]
    resistance: Optional[float]

    def to_dict(self) -> dict:
        return {
            "ts_code": self.ts_code,
            "signal": self.signal.value,
            "confidence": self.confidence,
            "triggers": self.triggers,
            "current_price": self.current_price,
            "support": self.support,
            "resistance": self.resistance,
        }


class SignalDetector:
    """
    综合交易信号检测器
    调用 TechnicalAnalyzer 计算各组指标，判断是否满足共振条件
    """

    def __init__(self):
        self.analyzer = TechnicalAnalyzer()

    def detect(self, ts_code: str, df: pd.DataFrame) -> Optional[TradeSignal]:
        """
        检测单只股票的交易信号
        :returns: TradeSignal 或 None（无信号）
        """
        if len(df) < 60:
            return None

        try:
            report = self.analyzer.analyze(df)
        except Exception as e:
            logger.error(f"技术分析失败 {ts_code}: {e}")
            return None

        if report.signal == Signal.NEUTRAL:
            return None

        # 置信度判断（共振组数越多越高）
        if report.active_groups >= 3:
            confidence = "高"
        elif report.active_groups == 2:
            confidence = "中"
        else:
            confidence = "低"
            # 只有1组共振，不触发信号
            return None

        triggers = [s.detail for s in report.signals if
                    (report.signal == Signal.BUY and s.score > 0) or
                    (report.signal == Signal.SELL and s.score < 0)]

        current_price = float(df["close"].iloc[-1])

        return TradeSignal(
            ts_code=ts_code,
            signal=report.signal,
            confidence=confidence,
            triggers=triggers,
            current_price=current_price,
            support=report.support,
            resistance=report.resistance,
        )

    def batch_detect(self, data: dict[str, pd.DataFrame]) -> list[TradeSignal]:
        """批量检测多只股票信号"""
        signals = []
        for ts_code, df in data.items():
            signal = self.detect(ts_code, df)
            if signal is not None:
                signals.append(signal)
        logger.info(f"批量检测完成: {len(data)}只 → {len(signals)}只触发信号")
        return signals
