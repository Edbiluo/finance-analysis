"""策略推荐器

根据个股特征自动推荐最适合的策略：
- 分析股票近期走势特征（趋势/震荡/突破前）
- 匹配最适合的策略
- 可同时推荐多个策略并排优先级
"""
import pandas as pd
from typing import List, Tuple
from .base import BaseStrategy
from . import STRATEGY_REGISTRY


class StrategyRecommender:
    """根据股票特征推荐策略"""

    def recommend(self, df: pd.DataFrame, stock_code: str = "", stock_name: str = "") -> List[Tuple[str, str, float]]:
        """分析股票特征并推荐策略

        Args:
            df: 近期日线数据（至少30天）
            stock_code: 股票代码
            stock_name: 股票名称

        Returns:
            List of (strategy_key, reason, score) sorted by score desc
        """
        if len(df) < 20:
            return [('breakout', '数据不足，默认推荐', 0.5)]

        # 计算特征
        features = self._extract_features(df)

        recommendations = []

        # 1. 评估突破策略适用度
        breakout_score = self._score_breakout(features)
        if breakout_score > 0.4:
            recommendations.append(('breakout', self._breakout_reason(features), breakout_score))

        # 2. 评估动量策略适用度
        momentum_score = self._score_momentum(features)
        if momentum_score > 0.4:
            recommendations.append(('momentum', self._momentum_reason(features), momentum_score))

        # 3. 评估VWAP回归策略适用度
        vwap_score = self._score_vwap(features)
        if vwap_score > 0.4:
            recommendations.append(('vwap', self._vwap_reason(features), vwap_score))

        # 4. 评估均线粘合策略适用度
        ma_burst_score = self._score_ma_burst(features)
        if ma_burst_score > 0.4:
            recommendations.append(('ma_burst', self._ma_burst_reason(features), ma_burst_score))

        # 5. 评估回踩策略适用度
        pullback_score = self._score_pullback(features)
        if pullback_score > 0.4:
            recommendations.append(('pullback', self._pullback_reason(features), pullback_score))

        # 按得分排序
        recommendations.sort(key=lambda x: x[2], reverse=True)

        # 至少返回一个推荐
        if not recommendations:
            recommendations.append(('vwap', '当前无明显特征，VWAP回归策略适用面最广', 0.5))

        return recommendations

    def _extract_features(self, df: pd.DataFrame) -> dict:
        """提取股票近期特征"""
        df = df.copy()
        df['ma5'] = df['close'].rolling(5).mean()
        df['ma10'] = df['close'].rolling(10).mean()
        df['ma20'] = df['close'].rolling(20).mean()
        df['vol_ma5'] = df['volume'].rolling(5).mean()
        df['pct_change'] = df['close'].pct_change()

        latest = df.iloc[-1]

        # 趋势特征
        recent_5d_return = (df['close'].iloc[-1] / df['close'].iloc[-6] - 1) if len(df) >= 6 else 0
        recent_10d_return = (df['close'].iloc[-1] / df['close'].iloc[-11] - 1) if len(df) >= 11 else 0
        recent_20d_return = (df['close'].iloc[-1] / df['close'].iloc[-21] - 1) if len(df) >= 21 else 0

        # 波动率
        volatility = df['pct_change'].tail(20).std() if len(df) >= 20 else 0.02

        # 均线排列
        ma_values = [latest.get('ma5', 0), latest.get('ma10', 0), latest.get('ma20', 0)]
        ma_bullish = all(pd.notna(v) for v in ma_values) and ma_values[0] > ma_values[1] > ma_values[2]

        # 均线粘合度
        if all(pd.notna(v) and v > 0 for v in ma_values):
            ma_convergence = (max(ma_values) - min(ma_values)) / min(ma_values)
        else:
            ma_convergence = 0.1

        # 量能
        avg_volume_ratio = (df['volume'].tail(5).mean() / df['volume'].tail(20).mean()) if len(df) >= 20 else 1

        # 连续上涨/下跌天数
        consecutive_up = 0
        for i in range(len(df)-1, max(len(df)-10, 0), -1):
            if df['pct_change'].iloc[i] > 0:
                consecutive_up += 1
            else:
                break

        consecutive_down = 0
        for i in range(len(df)-1, max(len(df)-10, 0), -1):
            if df['pct_change'].iloc[i] < 0:
                consecutive_down += 1
            else:
                break

        # 近期高点回撤
        recent_high = df['high'].tail(20).max()
        pullback_from_high = (recent_high - latest['close']) / recent_high if recent_high > 0 else 0

        # RSI
        delta = df['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss.replace(0, 1e-10)
        rsi = (100 - (100 / (1 + rs))).iloc[-1] if len(df) >= 14 else 50

        return {
            'recent_5d_return': recent_5d_return,
            'recent_10d_return': recent_10d_return,
            'recent_20d_return': recent_20d_return,
            'volatility': volatility,
            'ma_bullish': ma_bullish,
            'ma_convergence': ma_convergence,
            'avg_volume_ratio': avg_volume_ratio,
            'consecutive_up': consecutive_up,
            'consecutive_down': consecutive_down,
            'pullback_from_high': pullback_from_high,
            'rsi': rsi,
            'current_price': latest['close'],
            'ma5': latest.get('ma5', latest['close']),
            'ma10': latest.get('ma10', latest['close']),
            'ma20': latest.get('ma20', latest['close']),
        }

    def _score_breakout(self, f: dict) -> float:
        """评估突破策略适用度"""
        score = 0.0
        # 价格接近近期高点（蓄势待突破）
        if f['pullback_from_high'] < 0.03:
            score += 0.3
        # 量能放大
        if f['avg_volume_ratio'] > 1.3:
            score += 0.2
        # 均线多头
        if f['ma_bullish']:
            score += 0.2
        # 适中波动率
        if 0.015 < f['volatility'] < 0.04:
            score += 0.15
        # RSI中性
        if 40 < f['rsi'] < 70:
            score += 0.15
        return min(score, 1.0)

    def _score_momentum(self, f: dict) -> float:
        """评估动量策略适用度"""
        score = 0.0
        # 连续上涨
        if f['consecutive_up'] >= 3:
            score += 0.35
        # 近期涨幅好
        if f['recent_5d_return'] > 0.03:
            score += 0.25
        # 量能放大
        if f['avg_volume_ratio'] > 1.2:
            score += 0.2
        # RSI尚未超买
        if 50 < f['rsi'] < 75:
            score += 0.2
        return min(score, 1.0)

    def _score_vwap(self, f: dict) -> float:
        """评估VWAP回归策略适用度"""
        score = 0.0
        # 震荡市（波动率适中，无明显趋势）
        if abs(f['recent_10d_return']) < 0.05:
            score += 0.3
        # 当前在均线附近震荡
        if f['ma_convergence'] < 0.03:
            score += 0.2
        # RSI中性或偏低
        if 30 < f['rsi'] < 50:
            score += 0.25
        # 量能萎缩（震荡期量能通常萎缩）
        if f['avg_volume_ratio'] < 0.9:
            score += 0.15
        # 近期有下跌
        if f['consecutive_down'] >= 2:
            score += 0.1
        return min(score, 1.0)

    def _score_ma_burst(self, f: dict) -> float:
        """评估均线粘合策略适用度"""
        score = 0.0
        # 均线高度粘合
        if f['ma_convergence'] < 0.02:
            score += 0.4
        elif f['ma_convergence'] < 0.03:
            score += 0.2
        # 波动率收窄（盘整期）
        if f['volatility'] < 0.02:
            score += 0.25
        # 量能萎缩（蓄势）
        if f['avg_volume_ratio'] < 0.8:
            score += 0.2
        # 近期无明显涨跌
        if abs(f['recent_10d_return']) < 0.03:
            score += 0.15
        return min(score, 1.0)

    def _score_pullback(self, f: dict) -> float:
        """评估回踩策略适用度"""
        score = 0.0
        # 近期有过明显上涨
        if f['recent_20d_return'] > 0.05:
            score += 0.3
        # 当前正在回调
        if 0.03 < f['pullback_from_high'] < 0.1:
            score += 0.3
        # 缩量回调
        if f['avg_volume_ratio'] < 0.8:
            score += 0.2
        # 接近均线支撑
        price = f['current_price']
        ma10 = f['ma10']
        if pd.notna(ma10) and ma10 > 0 and abs(price - ma10) / ma10 < 0.02:
            score += 0.2
        return min(score, 1.0)

    def _breakout_reason(self, f: dict) -> str:
        return f"价格接近高点(回撤{f['pullback_from_high']*100:.1f}%), 量比{f['avg_volume_ratio']:.1f}, 具备突破条件"

    def _momentum_reason(self, f: dict) -> str:
        return f"连涨{f['consecutive_up']}天, 5日涨幅{f['recent_5d_return']*100:.1f}%, 动量充沛"

    def _vwap_reason(self, f: dict) -> str:
        return f"震荡走势, RSI={f['rsi']:.0f}偏低, 适合均值回归"

    def _ma_burst_reason(self, f: dict) -> str:
        return f"均线粘合度{f['ma_convergence']*100:.1f}%, 波动率{f['volatility']*100:.1f}%, 蓄势待发"

    def _pullback_reason(self, f: dict) -> str:
        return f"20日涨幅{f['recent_20d_return']*100:.1f}%, 回调{f['pullback_from_high']*100:.1f}%, 首次回踩"
