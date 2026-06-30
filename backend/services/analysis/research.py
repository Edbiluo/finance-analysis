"""
综合研报服务 - 金融专家视角
输出结构化操作建议：入场价、止损位、目标价、历史买卖点标注
"""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np
import pandas as pd
from loguru import logger


@dataclass
class BuySellPoint:
    date: str
    type: str          # "buy" | "sell"
    price: float
    reason: str


@dataclass
class Recommendation:
    action: str        # "强烈买入" | "买入" | "观望" | "卖出" | "强烈卖出"
    confidence: str    # "高" | "中" | "低"
    entry_low: float   # 建议入场区间低
    entry_high: float  # 建议入场区间高
    stop_loss: float   # 止损价
    target_1: float    # 第一目标价
    target_2: float    # 第二目标价
    hold_days: int     # 预期持有天数
    reasons: list[str] = field(default_factory=list)     # 看多/看空理由
    risks: list[str] = field(default_factory=list)       # 风险因素
    summary: str = ""  # 一句话总结

    def to_dict(self) -> dict:
        return {
            "action": self.action,
            "confidence": self.confidence,
            "entry_low": self.entry_low,
            "entry_high": self.entry_high,
            "stop_loss": self.stop_loss,
            "target_1": self.target_1,
            "target_2": self.target_2,
            "hold_days": self.hold_days,
            "reasons": self.reasons,
            "risks": self.risks,
            "summary": self.summary,
            "risk_reward": round((self.target_1 - self.entry_high) / (self.entry_high - self.stop_loss), 2)
            if self.entry_high > self.stop_loss else 0,
        }


class ResearchReportService:
    """
    综合研报服务
    整合技术面信号、支撑压力位、历史买卖点，输出可操作建议
    """

    def generate_report(self, ts_code: str, df: pd.DataFrame) -> dict:
        """
        生成完整研报
        :param df: 含 open/high/low/close/volume 的 DataFrame，按日期升序
        """
        if len(df) < 30:
            return {"error": "数据不足，无法生成研报"}

        closes = df["close"].values
        highs = df["high"].values
        lows = df["low"].values
        volumes = df["volume"].values if "volume" in df.columns else None

        # 1. 技术指标计算
        ma5  = self._ma(closes, 5)
        ma10 = self._ma(closes, 10)
        ma20 = self._ma(closes, 20)
        ma60 = self._ma(closes, 60) if len(closes) >= 60 else closes
        dif, dea, hist = self._macd(closes)
        rsi = self._rsi(closes, 14)
        upper, _, lower = self._bollinger(closes, 20, 2)

        cur = closes[-1]
        cur_ma5, cur_ma10, cur_ma20 = ma5[-1], ma10[-1], ma20[-1]
        cur_dif, cur_dea = dif[-1], dea[-1]
        prev_dif, prev_dea = dif[-2], dea[-2]
        cur_rsi = rsi[-1]

        # 2. 支撑位和压力位（用近期高低点+布林带）
        recent_high = float(np.max(highs[-20:]))
        recent_low  = float(np.min(lows[-20:]))
        support     = round(max(recent_low, lower[-1]), 2)
        resistance  = round(min(recent_high, upper[-1]), 2)

        # 3. 计算技术评分（-10到+10）
        score = 0
        reasons = []
        risks = []

        # 均线
        if cur > cur_ma5 > cur_ma10 > cur_ma20:
            score += 3
            reasons.append("均线多头排列，趋势向上")
        elif cur < cur_ma5 < cur_ma10 < cur_ma20:
            score -= 3
            risks.append("均线空头排列，趋势向下")
        elif cur > cur_ma20:
            score += 1
            reasons.append("价格站上20日均线")
        else:
            score -= 1
            risks.append("价格跌破20日均线")

        # MACD
        if prev_dif < prev_dea and cur_dif > cur_dea:
            score += 2
            reasons.append(f"MACD金叉（{'零轴上方' if cur_dif > 0 else '零轴下方'}）")
        elif prev_dif > prev_dea and cur_dif < cur_dea:
            score -= 2
            risks.append("MACD死叉，动能转弱")
        elif cur_dif > cur_dea and cur_dif > 0:
            score += 1
            reasons.append("MACD零轴上方运行")

        # RSI
        if 40 <= cur_rsi <= 65:
            score += 1
            reasons.append(f"RSI={cur_rsi:.0f} 处于健康区间")
        elif cur_rsi < 30:
            score += 1
            reasons.append(f"RSI={cur_rsi:.0f} 超卖，存在反弹机会")
        elif cur_rsi > 75:
            score -= 2
            risks.append(f"RSI={cur_rsi:.0f} 超买，注意回调风险")

        # 量价（如果有成交量）
        if volumes is not None:
            vol_ma20 = np.mean(volumes[-20:])
            cur_vol = volumes[-1]
            vol_ratio = cur_vol / vol_ma20 if vol_ma20 > 0 else 1
            pct = (closes[-1] - closes[-2]) / closes[-2]
            if vol_ratio > 1.5 and pct > 0:
                score += 1
                reasons.append(f"放量上涨（量比{vol_ratio:.1f}），买盘积极")
            elif vol_ratio > 1.5 and pct < 0:
                score -= 1
                risks.append(f"放量下跌（量比{vol_ratio:.1f}），卖压较重")

        # 4. 生成操作建议
        recommendation = self._make_recommendation(score, cur, support, resistance, reasons, risks)

        # 5. 生成历史买卖点（最近60天内的MACD金叉死叉）
        buy_sell_points = self._find_historical_signals(df, dif, dea, ma5, ma10)

        return {
            "recommendation": recommendation.to_dict(),
            "score": score,
            "buy_sell_points": [
                {"date": p.date, "type": p.type, "price": p.price, "reason": p.reason}
                for p in buy_sell_points
            ],
            "levels": {
                "support": support,
                "resistance": resistance,
                "ma5": round(cur_ma5, 2),
                "ma10": round(cur_ma10, 2),
                "ma20": round(cur_ma20, 2),
            },
            "indicators": {
                "rsi": round(cur_rsi, 1),
                "macd_dif": round(cur_dif, 4),
                "macd_dea": round(cur_dea, 4),
                "vol_ratio": round(volumes[-1] / np.mean(volumes[-20:]), 2) if volumes is not None else None,
            },
        }

    def _make_recommendation(
        self, score: int, cur: float, support: float, resistance: float,
        reasons: list, risks: list
    ) -> Recommendation:
        """根据评分生成结构化操作建议"""

        # 止损：支撑位下方2%
        stop_loss = round(support * 0.98, 2)
        # 入场区间：当前价±1%
        entry_low  = round(cur * 0.99, 2)
        entry_high = round(cur * 1.01, 2)
        # 目标价基于压力位和涨幅空间
        up_space = resistance - cur
        target_1 = round(resistance, 2)
        target_2 = round(cur + up_space * 2, 2)

        if score >= 5:
            action, confidence, hold_days = "强烈买入", "高", 10
            summary = f"多重技术指标共振向上，建议在 {entry_low}~{entry_high} 区间积极入场"
        elif score >= 3:
            action, confidence, hold_days = "买入", "中", 7
            summary = f"技术面偏多，可在回调至 {entry_low} 附近轻仓介入"
        elif score >= 1:
            action, confidence, hold_days = "观望偏多", "低", 5
            summary = f"信号不够明确，等待更多确认信号，关注 {entry_low} 能否守住"
        elif score >= -1:
            action, confidence, hold_days = "观望", "低", 0
            summary = "当前无明显操作机会，保持观望，等待方向明朗"
        elif score >= -3:
            action, confidence, hold_days = "减持", "中", 0
            summary = f"技术面偏弱，持仓注意止损，跌破 {stop_loss} 及时离场"
        else:
            action, confidence, hold_days = "卖出", "高", 0
            summary = f"多项技术指标看空，建议轻仓或离场，止损位 {stop_loss}"

        if not reasons:
            reasons = ["无明显看多信号"]
        if not risks:
            risks = ["注意大盘整体环境变化"]

        risks.append("⚠️ 以上分析仅供参考，不构成投资建议，操作风险自担")

        return Recommendation(
            action=action, confidence=confidence,
            entry_low=entry_low, entry_high=entry_high,
            stop_loss=stop_loss, target_1=target_1, target_2=target_2,
            hold_days=hold_days, reasons=reasons, risks=risks, summary=summary,
        )

    def _find_historical_signals(
        self, df: pd.DataFrame, dif: np.ndarray, dea: np.ndarray,
        ma5: np.ndarray, ma10: np.ndarray
    ) -> list[BuySellPoint]:
        """识别最近60根K线内的买卖点（MACD金叉死叉 + 均线交叉）"""
        points = []
        n = min(len(df), 60)
        dates = [str(d) for d in df.index[-n:]] if hasattr(df.index[0], 'date') else \
                [str(df.iloc[i].get('trade_date', i)) for i in range(len(df) - n, len(df))]

        closes = df["close"].values
        start = len(closes) - n

        for i in range(start + 1, len(closes)):
            idx = i - start  # dates 索引
            if idx >= len(dates):
                break

            # MACD 金叉
            if dif[i-1] < dea[i-1] and dif[i] >= dea[i] and abs(dif[i]) < abs(closes[i]) * 0.05:
                points.append(BuySellPoint(
                    date=dates[idx], type="buy", price=round(closes[i], 2),
                    reason="MACD金叉"
                ))
            # MACD 死叉
            elif dif[i-1] > dea[i-1] and dif[i] <= dea[i] and abs(dif[i]) < abs(closes[i]) * 0.05:
                points.append(BuySellPoint(
                    date=dates[idx], type="sell", price=round(closes[i], 2),
                    reason="MACD死叉"
                ))
            # MA5 上穿 MA10（金叉）
            elif ma5[i-1] < ma10[i-1] and ma5[i] >= ma10[i]:
                points.append(BuySellPoint(
                    date=dates[idx], type="buy", price=round(closes[i], 2),
                    reason="均线金叉"
                ))
            # MA5 下穿 MA10（死叉）
            elif ma5[i-1] > ma10[i-1] and ma5[i] <= ma10[i]:
                points.append(BuySellPoint(
                    date=dates[idx], type="sell", price=round(closes[i], 2),
                    reason="均线死叉"
                ))

        return points[-10:]  # 最近10个信号

    # ===== 技术指标工具 =====
    @staticmethod
    def _ma(data: np.ndarray, n: int) -> np.ndarray:
        result = np.full_like(data, np.nan, dtype=float)
        for i in range(n - 1, len(data)):
            result[i] = np.mean(data[i - n + 1:i + 1])
        return result

    @staticmethod
    def _ema(data: np.ndarray, n: int) -> np.ndarray:
        result = np.zeros_like(data, dtype=float)
        k = 2.0 / (n + 1)
        result[0] = data[0]
        for i in range(1, len(data)):
            result[i] = data[i] * k + result[i-1] * (1 - k)
        return result

    def _macd(self, c, fast=12, slow=26, sig=9):
        dif = self._ema(c, fast) - self._ema(c, slow)
        dea = self._ema(dif, sig)
        return dif, dea, (dif - dea) * 2

    @staticmethod
    def _rsi(c: np.ndarray, n: int = 14) -> np.ndarray:
        d = np.diff(c)
        g = np.where(d > 0, d, 0)
        l_ = np.where(d < 0, -d, 0)
        ag = np.convolve(g, np.ones(n)/n, 'valid')
        al = np.convolve(l_, np.ones(n)/n, 'valid')
        rsi = 100 - 100 / (1 + ag / (al + 1e-9))
        pad = np.full(len(c) - len(rsi), np.nan)
        return np.concatenate([pad, rsi])

    def _bollinger(self, c, n=20, k=2):
        mid = self._ma(c, n)
        std = np.array([np.std(c[max(0, i-n+1):i+1]) for i in range(len(c))])
        return mid + k * std, mid, mid - k * std
