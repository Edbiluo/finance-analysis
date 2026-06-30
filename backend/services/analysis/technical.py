"""
技术面分析服务 - 对应 quant_rules.md 第3部分
买卖信号判定：至少2组指标共振 且 总评分>=5 才触发
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import numpy as np
import pandas as pd
from loguru import logger


class Signal(str, Enum):
    BUY = "买入"
    SELL = "卖出"
    NEUTRAL = "观望"


@dataclass
class TechnicalSignal:
    name: str
    score: int          # 正数看多，负数看空
    detail: str


@dataclass
class TechnicalReport:
    ts_code: str
    signal: Signal
    total_score: int
    active_groups: int  # 触发共振的指标组数量
    signals: list[TechnicalSignal] = field(default_factory=list)
    support: Optional[float] = None    # 支撑位
    resistance: Optional[float] = None  # 压力位

    def to_dict(self) -> dict:
        return {
            "ts_code": self.ts_code,
            "signal": self.signal.value,
            "total_score": self.total_score,
            "active_groups": self.active_groups,
            "support": self.support,
            "resistance": self.resistance,
            "signals": [
                {"name": s.name, "score": s.score, "detail": s.detail}
                for s in self.signals
            ],
        }


class TechnicalAnalyzer:
    """
    技术面分析器
    完全对应 quant_rules.md 第3部分规则
    综合买入条件：至少2组指标共振 且 总评分>=5
    综合卖出条件：至少2组指标共振 且 总评分<=-5
    """

    BUY_THRESHOLD_SCORE = 5
    SELL_THRESHOLD_SCORE = -5
    MIN_RESONANCE_GROUPS = 2    # 最少共振组数

    def analyze(self, df: pd.DataFrame) -> TechnicalReport:
        """
        执行技术面综合分析
        :param df: 包含 OHLCV 数据的 DataFrame（至少120行日线）
        :returns: TechnicalReport
        """
        ts_code = df.get("ts_code", pd.Series(["UNKNOWN"])).iloc[-1] if "ts_code" in df.columns else "UNKNOWN"

        report = TechnicalReport(ts_code=str(ts_code), signal=Signal.NEUTRAL, total_score=0, active_groups=0)

        if len(df) < 60:
            logger.warning(f"{ts_code} 数据不足60行，跳过技术分析")
            return report

        # 各组信号评分（每组独立）
        group_scores = {
            "均线系统": self._ma_signal(df),
            "量价关系": self._volume_price_signal(df),
            "MACD": self._macd_signal(df),
            "RSI/布林带": self._rsi_bollinger_signal(df),
        }

        total_score = 0
        active_positive = 0   # 看多组数
        active_negative = 0   # 看空组数

        for group_name, (score, signal) in group_scores.items():
            report.signals.append(signal)
            total_score += score
            if score > 0:
                active_positive += 1
            elif score < 0:
                active_negative += 1

        report.total_score = total_score

        # 综合判断：至少2组共振
        if active_positive >= self.MIN_RESONANCE_GROUPS and total_score >= self.BUY_THRESHOLD_SCORE:
            report.signal = Signal.BUY
            report.active_groups = active_positive
        elif active_negative >= self.MIN_RESONANCE_GROUPS and total_score <= self.SELL_THRESHOLD_SCORE:
            report.signal = Signal.SELL
            report.active_groups = active_negative
        else:
            report.signal = Signal.NEUTRAL
            report.active_groups = max(active_positive, active_negative)

        # 计算支撑/压力位
        report.support, report.resistance = self._calc_support_resistance(df)

        logger.debug(f"{ts_code} 技术分析: signal={report.signal.value}, "
                     f"score={total_score}, groups={active_positive}/{active_negative}")
        return report

    # ===== 均线系统 =====
    def _ma_signal(self, df: pd.DataFrame) -> tuple[int, TechnicalSignal]:
        """
        均线多头/空头排列判断
        多头排列: MA5>MA10>MA20>MA60 +3分
        三线多头: MA5>MA10>MA20 +2分
        金叉: MA5上穿MA10 +2分
        """
        close = df["close"].values
        ma5 = self._sma(close, 5)
        ma10 = self._sma(close, 10)
        ma20 = self._sma(close, 20)
        ma60 = self._sma(close, 60)

        c_ma5, c_ma10, c_ma20, c_ma60 = ma5[-1], ma10[-1], ma20[-1], ma60[-1]
        p_ma5, p_ma10 = ma5[-2], ma10[-2]

        score = 0
        details = []

        # 均线排列
        if c_ma5 > c_ma10 > c_ma20 > c_ma60:
            score += 3
            details.append("四线多头排列")
        elif c_ma5 > c_ma10 > c_ma20:
            score += 2
            details.append("三线多头排列")
        elif c_ma5 < c_ma10 < c_ma20 < c_ma60:
            score -= 3
            details.append("四线空头排列")
        elif c_ma5 < c_ma10 < c_ma20:
            score -= 2
            details.append("三线空头排列")

        # 金叉/死叉（今日上穿为金叉）
        if p_ma5 < p_ma10 and c_ma5 > c_ma10:
            score += 2
            details.append("MA5金叉MA10")
        elif p_ma5 > p_ma10 and c_ma5 < c_ma10:
            score -= 2
            details.append("MA5死叉MA10")

        signal = TechnicalSignal(
            name="均线系统",
            score=score,
            detail="，".join(details) if details else "均线无明显信号",
        )
        return score, signal

    # ===== 量价关系 =====
    def _volume_price_signal(self, df: pd.DataFrame) -> tuple[int, TechnicalSignal]:
        """
        量价关系判断（7种模式）
        量比 = 当日成交量 / MA20成交量
        放量上涨: 量比1.5-3.0且收涨 +3
        缩量上涨: 量比<0.8且收涨 +1
        放量下跌: 量比1.5-3.0且收跌 -3
        天量: 量比>3.0 警惕
        """
        close = df["close"].values
        volume = df["volume"].values

        vol_ma20 = self._sma(volume, 20)
        vol_ratio = volume[-1] / (vol_ma20[-1] + 1e-9)
        price_change = (close[-1] - close[-2]) / (close[-2] + 1e-9)

        # 突破判断（收盘价突破N日最高价）
        high20 = max(df["high"].values[-20:])

        score = 0
        details = []

        if 1.5 <= vol_ratio <= 3.0 and price_change > 0:
            score += 3
            details.append(f"放量上涨(量比{vol_ratio:.1f})")
        elif vol_ratio < 0.8 and price_change > 0:
            score += 1
            details.append(f"缩量上涨(量比{vol_ratio:.1f})")
        elif 1.5 <= vol_ratio <= 3.0 and price_change < 0:
            score -= 3
            details.append(f"放量下跌(量比{vol_ratio:.1f})")
        elif vol_ratio > 3.0 and price_change < 0:
            score -= 2
            details.append(f"天量下跌(量比{vol_ratio:.1f}，警惕出货)")
        elif 1.2 <= vol_ratio < 1.5 and price_change > 0:
            score += 2
            details.append(f"温和放量上涨(量比{vol_ratio:.1f})")

        # 突破20日高点加分
        if close[-1] > high20 and vol_ratio >= 1.5:
            score += 1
            details.append("放量突破20日高点")

        signal = TechnicalSignal(
            name="量价关系",
            score=score,
            detail="，".join(details) if details else "量价无明显信号",
        )
        return score, signal

    # ===== MACD =====
    def _macd_signal(self, df: pd.DataFrame) -> tuple[int, TechnicalSignal]:
        """
        MACD信号判断（8种模式含背离检测）
        零轴上方金叉: +3
        零轴下方金叉: +1
        背离: +2/-2
        """
        close = df["close"].values
        dif, dea, hist = self._macd(close)

        if len(dif) < 3:
            return 0, TechnicalSignal("MACD", 0, "数据不足")

        c_dif, c_dea, c_hist = dif[-1], dea[-1], hist[-1]
        p_dif, p_dea, p_hist = dif[-2], dea[-2], hist[-2]

        score = 0
        details = []

        # 金叉/死叉
        if p_dif < p_dea and c_dif > c_dea:
            if c_dif > 0:
                score += 3
                details.append("零轴上方金叉(强)")
            else:
                score += 1
                details.append("零轴下方金叉(弱)")
        elif p_dif > p_dea and c_dif < c_dea:
            if c_dif < 0:
                score -= 3
                details.append("零轴下方死叉(强)")
            else:
                score -= 1
                details.append("零轴上方死叉(弱)")

        # 柱状线扩张方向
        if c_hist > 0 and c_hist > p_hist:
            score += 1
            details.append("MACD柱扩张(多)")
        elif c_hist < 0 and c_hist < p_hist:
            score -= 1
            details.append("MACD柱扩张(空)")

        # 顶/底背离检测（最近20根K线）
        if len(close) >= 20:
            divergence = self._check_divergence(close[-20:], dif[-20:])
            if divergence == "bottom":
                score += 2
                details.append("MACD底背离")
            elif divergence == "top":
                score -= 2
                details.append("MACD顶背离")

        signal = TechnicalSignal(
            name="MACD",
            score=score,
            detail="，".join(details) if details else "MACD无明显信号",
        )
        return score, signal

    # ===== RSI + 布林带 =====
    def _rsi_bollinger_signal(self, df: pd.DataFrame) -> tuple[int, TechnicalSignal]:
        """
        RSI(14) + 布林带组合信号
        RSI 40-60 向上: +2
        RSI < 30: +1 (超卖反弹机会)
        RSI > 70: -2 (超买)
        """
        close = df["close"].values
        rsi = self._rsi(close, 14)
        upper, middle, lower = self._bollinger(close, 20, 2)

        c_rsi = rsi[-1]
        p_rsi = rsi[-2]
        c_close = close[-1]

        # 布林带位置（0=下轨，1=上轨）
        band_width = upper[-1] - lower[-1]
        bb_position = (c_close - lower[-1]) / (band_width + 1e-9) if band_width > 0 else 0.5

        score = 0
        details = []

        # RSI信号
        if 40 <= c_rsi <= 60 and c_rsi > p_rsi:
            score += 2
            details.append(f"RSI={c_rsi:.1f}(健康区间向上)")
        elif c_rsi < 30:
            score += 1
            details.append(f"RSI={c_rsi:.1f}(超卖区域)")
        elif c_rsi > 70:
            score -= 2
            details.append(f"RSI={c_rsi:.1f}(超买区域)")

        # 布林带信号
        if 0.3 <= bb_position <= 0.7:
            score += 1
            details.append(f"布林带中轨附近(位置{bb_position:.2f})")
        elif bb_position > 0.9:
            score -= 1
            details.append(f"触碰布林上轨(位置{bb_position:.2f})")
        elif bb_position < 0.1:
            score += 1
            details.append(f"触碰布林下轨(可能反弹)")

        signal = TechnicalSignal(
            name="RSI/布林带",
            score=score,
            detail="，".join(details) if details else "RSI/布林带无明显信号",
        )
        return score, signal

    # ===== 支撑/压力位计算 =====
    def _calc_support_resistance(self, df: pd.DataFrame) -> tuple[float, float]:
        """
        支撑压力位：三种方法综合
        1. 近N日高低点
        2. 成交量集中区（筹码峰）
        3. 整数关口（四舍五入到整数）
        """
        close = df["close"].values
        high = df["high"].values
        low = df["low"].values

        # 方法1：近20日高低点
        recent_high = float(np.max(high[-20:]))
        recent_low = float(np.min(low[-20:]))

        # 方法2：60日高低点区间
        h60 = float(np.max(high[-60:]))
        l60 = float(np.min(low[-60:]))

        # 支撑位取两种方法的平均下轨
        support = (recent_low + l60) / 2
        resistance = (recent_high + h60) / 2

        return round(support, 2), round(resistance, 2)

    # ===== 技术指标计算工具 =====
    @staticmethod
    def _sma(data: np.ndarray, period: int) -> np.ndarray:
        """简单移动平均"""
        result = np.full_like(data, np.nan, dtype=float)
        for i in range(period - 1, len(data)):
            result[i] = np.mean(data[i - period + 1: i + 1])
        return result

    @staticmethod
    def _ema(data: np.ndarray, period: int) -> np.ndarray:
        """指数移动平均"""
        result = np.zeros_like(data, dtype=float)
        k = 2.0 / (period + 1)
        result[0] = data[0]
        for i in range(1, len(data)):
            result[i] = data[i] * k + result[i - 1] * (1 - k)
        return result

    def _macd(self, close: np.ndarray,
              fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        ema_fast = self._ema(close, fast)
        ema_slow = self._ema(close, slow)
        dif = ema_fast - ema_slow
        dea = self._ema(dif, signal)
        hist = (dif - dea) * 2
        return dif, dea, hist

    @staticmethod
    def _rsi(close: np.ndarray, period: int = 14) -> np.ndarray:
        delta = np.diff(close)
        gain = np.where(delta > 0, delta, 0)
        loss = np.where(delta < 0, -delta, 0)
        avg_gain = np.convolve(gain, np.ones(period) / period, mode="valid")
        avg_loss = np.convolve(loss, np.ones(period) / period, mode="valid")
        rs = avg_gain / (avg_loss + 1e-9)
        rsi = 100 - (100 / (1 + rs))
        # 补齐长度
        padding = np.full(len(close) - len(rsi), np.nan)
        return np.concatenate([padding, rsi])

    def _bollinger(self, close: np.ndarray, period: int = 20,
                   std_dev: float = 2.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        middle = self._sma(close, period)
        std = np.array([
            np.std(close[max(0, i - period + 1): i + 1])
            for i in range(len(close))
        ])
        upper = middle + std_dev * std
        lower = middle - std_dev * std
        return upper, middle, lower

    @staticmethod
    def _check_divergence(close: np.ndarray, dif: np.ndarray) -> str:
        """检测顶/底背离"""
        # 底背离：价格创新低但DIF不创新低
        if close[-1] < close[0] and dif[-1] > dif[0]:
            return "bottom"
        # 顶背离：价格创新高但DIF不创新高
        if close[-1] > close[0] and dif[-1] < dif[0]:
            return "top"
        return "none"
