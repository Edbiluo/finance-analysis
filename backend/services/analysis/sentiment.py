"""
市场情绪分析服务 - 对应 quant_rules.md 第4部分
输出0-100情绪评分，映射到仓位建议
"""
from dataclasses import dataclass
from typing import Optional
from loguru import logger

from backend.services.data_feed.akshare_feed import AKShareFeed


@dataclass
class SentimentScore:
    total_score: float          # 总分 0-100
    position_ratio: float       # 建议仓位比例 0-1
    market_state: str           # 市场状态描述
    detail: dict                # 各子项得分

    def to_dict(self) -> dict:
        return {
            "total_score": self.total_score,
            "position_ratio": self.position_ratio,
            "market_state": self.market_state,
            "detail": self.detail,
        }


class MarketSentimentAnalyzer:
    """
    市场情绪分析器
    完全对应 quant_rules.md 第4部分规则（100分制）

    评分构成：
    - 涨跌家数比：±20分
    - 涨停/跌停数量：±15分
    - 北向资金连续流向：±15分
    - 融资余额变化率：±10分

    总分 → 仓位建议：
    80+  → 最高80%仓位
    60-80 → 60%仓位
    40-60 → 40%仓位（震荡）
    20-40 → 20%仓位
    <20   → 空仓
    """

    def __init__(self):
        self.feed = AKShareFeed()

    def calculate(self, data: dict) -> SentimentScore:
        """
        计算市场情绪评分
        :param data: 包含市场情绪指标的字典
        """
        base_score = 50.0   # 基础50分（中性）
        detail = {}

        # 1. 涨跌家数比（±20分）
        ad_score = self._score_advance_decline(
            data.get("advance_count", 0),
            data.get("decline_count", 0),
        )
        detail["涨跌家数"] = ad_score
        base_score += ad_score

        # 2. 涨停/跌停数量（±15分）
        limit_score = self._score_limit_updown(
            data.get("limit_up_count", 0),
            data.get("limit_down_count", 0),
        )
        detail["涨停跌停"] = limit_score
        base_score += limit_score

        # 3. 北向资金（±15分）
        north_score = self._score_northbound(
            data.get("northbound_net", 0),
            data.get("northbound_net_5d", 0),
        )
        detail["北向资金"] = north_score
        base_score += north_score

        # 4. 融资余额变化率（±10分）
        margin_score = self._score_margin(
            data.get("margin_balance_change_rate", 0),
        )
        detail["融资余额"] = margin_score
        base_score += margin_score

        # 分数截断到 [0, 100]
        total = max(0.0, min(100.0, base_score))

        # 仓位建议映射
        position_ratio, market_state = self._score_to_position(total)

        logger.info(f"市场情绪评分: {total:.1f}分，建议仓位: {position_ratio:.0%}，状态: {market_state}")

        return SentimentScore(
            total_score=round(total, 1),
            position_ratio=position_ratio,
            market_state=market_state,
            detail=detail,
        )

    def calculate_and_save_today(self) -> Optional[SentimentScore]:
        """拉取当日数据并计算，结果存库"""
        try:
            data = self.feed.get_market_breadth()
            if data is None:
                logger.warning("获取市场情绪数据失败")
                return None
            score = self.calculate(data)
            self._save_to_db(data, score)
            return score
        except Exception as e:
            logger.error(f"计算市场情绪失败: {e}")
            return None

    # ===== 子项评分 =====

    @staticmethod
    def _score_advance_decline(advance: int, decline: int) -> float:
        """涨跌家数比，±20分"""
        total = advance + decline
        if total == 0:
            return 0.0
        ratio = advance / total   # 0~1

        # ratio > 0.7: +20（强烈看多）
        # ratio > 0.6: +10
        # ratio 0.4-0.6: 0（震荡）
        # ratio < 0.4: -10
        # ratio < 0.3: -20（强烈看空）
        if ratio > 0.70:
            return 20.0
        elif ratio > 0.60:
            return 10.0
        elif ratio > 0.40:
            return 0.0
        elif ratio > 0.30:
            return -10.0
        else:
            return -20.0

    @staticmethod
    def _score_limit_updown(limit_up: int, limit_down: int) -> float:
        """涨停跌停数量，±15分"""
        # 涨停>100 +15，50-100 +8，20-50 +3
        # 跌停>50  -15，20-50 -8，10-20 -5
        score = 0.0
        if limit_up > 100:
            score += 15.0
        elif limit_up > 50:
            score += 8.0
        elif limit_up > 20:
            score += 3.0

        if limit_down > 50:
            score -= 15.0
        elif limit_down > 20:
            score -= 8.0
        elif limit_down > 10:
            score -= 5.0

        return max(-15.0, min(15.0, score))

    @staticmethod
    def _score_northbound(net_today: float, net_5d: float) -> float:
        """北向资金净流入，±15分（亿元）"""
        score = 0.0
        # 当日净流入
        if net_today > 30:
            score += 8.0
        elif net_today > 10:
            score += 4.0
        elif net_today > 0:
            score += 2.0
        elif net_today < -30:
            score -= 8.0
        elif net_today < -10:
            score -= 4.0
        else:
            score -= 2.0

        # 5日累计趋势
        if net_5d > 100:
            score += 7.0
        elif net_5d > 50:
            score += 4.0
        elif net_5d > 0:
            score += 1.0
        elif net_5d < -100:
            score -= 7.0
        elif net_5d < -50:
            score -= 4.0
        else:
            score -= 1.0

        return max(-15.0, min(15.0, score))

    @staticmethod
    def _score_margin(change_rate: float) -> float:
        """融资余额变化率，±10分（百分比）"""
        if change_rate > 2.0:
            return 10.0
        elif change_rate > 0.5:
            return 5.0
        elif change_rate > -0.5:
            return 0.0
        elif change_rate > -2.0:
            return -5.0
        else:
            return -10.0

    @staticmethod
    def _score_to_position(score: float) -> tuple[float, str]:
        """情绪评分 → 仓位建议"""
        if score >= 80:
            return 0.80, "市场情绪极度乐观，最高仓位80%"
        elif score >= 60:
            return 0.60, "市场情绪偏乐观，建议仓位60%"
        elif score >= 40:
            return 0.40, "市场震荡，建议仓位40%"
        elif score >= 20:
            return 0.20, "市场情绪偏悲观，轻仓20%"
        else:
            return 0.00, "市场情绪极度悲观，建议空仓"

    def _save_to_db(self, raw_data: dict, score: SentimentScore) -> None:
        """保存情绪评分到数据库"""
        from backend.core.database import get_db_session
        from backend.models.market_sentiment import MarketSentiment
        from datetime import date

        with get_db_session() as session:
            existing = session.query(MarketSentiment).filter_by(
                trade_date=date.today()
            ).first()
            if existing:
                existing.sentiment_score = score.total_score
                existing.position_suggestion = score.position_ratio
            else:
                record = MarketSentiment(
                    trade_date=date.today(),
                    advance_count=raw_data.get("advance_count"),
                    decline_count=raw_data.get("decline_count"),
                    limit_up_count=raw_data.get("limit_up_count"),
                    limit_down_count=raw_data.get("limit_down_count"),
                    northbound_net=raw_data.get("northbound_net"),
                    northbound_net_5d=raw_data.get("northbound_net_5d"),
                    margin_balance_change_rate=raw_data.get("margin_balance_change_rate"),
                    sentiment_score=score.total_score,
                    position_suggestion=score.position_ratio,
                )
                session.add(record)
            session.commit()
