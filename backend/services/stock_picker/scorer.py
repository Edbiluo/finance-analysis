"""
综合评分与排名系统

整合基本面(40分)、技术面(30分)、情绪面(30分)三大因子，
计算总分(0-100)并进行分级推荐。
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

import pandas as pd
from loguru import logger

from backend.services.stock_picker.factors import (
    FactorGroupResult,
    FundamentalFactorScorer,
    SentimentFactorScorer,
    TechnicalFactorScorer,
)


class StockRating(str, Enum):
    """股票评级分类"""

    STRONG_BUY = "强烈推荐"  # >= 80分
    BUY = "推荐"  # >= 65分
    HOLD = "观望"  # >= 50分
    AVOID = "回避"  # < 50分


@dataclass
class StockScoreResult:
    """单只股票的综合评分结果"""

    stock_code: str
    stock_name: str
    total_score: float
    rating: StockRating
    fundamental_result: FactorGroupResult
    technical_result: FactorGroupResult
    sentiment_result: FactorGroupResult
    detail: dict = field(default_factory=dict)


class ComprehensiveScorer:
    """
    综合评分器

    整合三大类因子评分，对股票池进行打分和排名，
    输出按总分降序排列的TOP 20推荐列表。
    """

    # 评级阈值
    RATING_THRESHOLDS: dict[str, float] = {
        "strong_buy": 80.0,
        "buy": 65.0,
        "hold": 50.0,
    }

    # 默认输出数量
    DEFAULT_TOP_N: int = 20

    def __init__(self) -> None:
        self._fundamental_scorer = FundamentalFactorScorer()
        self._technical_scorer = TechnicalFactorScorer()
        self._sentiment_scorer = SentimentFactorScorer()

    def score_single(self, stock_data: dict) -> StockScoreResult:
        """
        对单只股票进行综合评分

        Args:
            stock_data: 包含所有因子指标的字典，需包含以下基础字段：
                - stock_code: 股票代码
                - stock_name: 股票名称
                其余字段参见各因子评分器的文档。

        Returns:
            StockScoreResult: 综合评分结果
        """
        stock_code = stock_data.get("stock_code", "UNKNOWN")
        stock_name = stock_data.get("stock_name", "未知")

        # 分别计算三大类因子得分
        fundamental_result = self._fundamental_scorer.calculate(stock_data)
        technical_result = self._technical_scorer.calculate(stock_data)
        sentiment_result = self._sentiment_scorer.calculate(stock_data)

        # 汇总总分（满分100分 = 基本面40 + 技术面30 + 情绪面30）
        total_score = (
            fundamental_result.total_score
            + technical_result.total_score
            + sentiment_result.total_score
        )

        # 根据总分判定评级
        rating = self._classify(total_score)

        logger.info(
            f"[{stock_code}]{stock_name} 综合评分: {total_score:.2f}/100 "
            f"(基本面={fundamental_result.total_score:.1f}, "
            f"技术面={technical_result.total_score:.1f}, "
            f"情绪面={sentiment_result.total_score:.1f}) -> {rating.value}"
        )

        return StockScoreResult(
            stock_code=stock_code,
            stock_name=stock_name,
            total_score=total_score,
            rating=rating,
            fundamental_result=fundamental_result,
            technical_result=technical_result,
            sentiment_result=sentiment_result,
        )

    def score_batch(
        self, stock_data_list: list[dict], top_n: Optional[int] = None
    ) -> list[StockScoreResult]:
        """
        批量评分并按总分降序排列，返回TOP N结果

        Args:
            stock_data_list: 股票数据字典列表
            top_n: 返回前N只股票，默认20

        Returns:
            list[StockScoreResult]: 按总分降序排列的评分结果
        """
        if top_n is None:
            top_n = self.DEFAULT_TOP_N

        logger.info(f"开始批量评分，共 {len(stock_data_list)} 只股票")

        results: list[StockScoreResult] = []
        for stock_data in stock_data_list:
            try:
                result = self.score_single(stock_data)
                results.append(result)
            except Exception as e:
                stock_code = stock_data.get("stock_code", "UNKNOWN")
                logger.error(f"评分异常 [{stock_code}]: {e}")
                continue

        # 按总分降序排列
        results.sort(key=lambda x: x.total_score, reverse=True)

        # 取TOP N
        top_results = results[:top_n]

        logger.info(
            f"批量评分完成，有效结果 {len(results)} 只，"
            f"返回TOP {top_n}，最高分={top_results[0].total_score:.2f}"
            if top_results
            else f"批量评分完成，无有效结果"
        )

        return top_results

    def to_dataframe(self, results: list[StockScoreResult]) -> pd.DataFrame:
        """
        将评分结果转换为DataFrame，便于展示和导出

        Args:
            results: 评分结果列表

        Returns:
            pd.DataFrame: 结构化结果表
        """
        records = []
        for r in results:
            records.append(
                {
                    "股票代码": r.stock_code,
                    "股票名称": r.stock_name,
                    "总分": round(r.total_score, 2),
                    "基本面": round(r.fundamental_result.total_score, 2),
                    "技术面": round(r.technical_result.total_score, 2),
                    "情绪面": round(r.sentiment_result.total_score, 2),
                    "评级": r.rating.value,
                }
            )

        df = pd.DataFrame(records)
        if not df.empty:
            df.index = range(1, len(df) + 1)
            df.index.name = "排名"

        return df

    def _classify(self, score: float) -> StockRating:
        """
        根据总分进行评级分类

        规则:
            >= 80分: 强烈推荐
            >= 65分: 推荐
            >= 50分: 观望
            <  50分: 回避
        """
        if score >= self.RATING_THRESHOLDS["strong_buy"]:
            return StockRating.STRONG_BUY
        elif score >= self.RATING_THRESHOLDS["buy"]:
            return StockRating.BUY
        elif score >= self.RATING_THRESHOLDS["hold"]:
            return StockRating.HOLD
        else:
            return StockRating.AVOID
