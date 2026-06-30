"""
多因子评分计算模块

包含基本面因子(40分)、技术面因子(30分)、情绪面因子(30分)三大类评分逻辑。
"""

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from loguru import logger


@dataclass
class FactorScore:
    """单因子评分结果"""

    name: str
    score: float
    max_score: float
    detail: str = ""


@dataclass
class FactorGroupResult:
    """因子组评分汇总"""

    group_name: str
    total_score: float
    max_score: float
    factors: list[FactorScore] = field(default_factory=list)


class FundamentalFactorScorer:
    """
    基本面因子评分器（满分40分）

    包含：ROE、净利润增速、营收增速、毛利率、资产负债率、
    经营现金流/净利润、PE分位数等7个子因子。
    """

    MAX_SCORE: float = 40.0

    def calculate(self, stock_data: dict) -> FactorGroupResult:
        """
        计算基本面综合得分

        Args:
            stock_data: 包含基本面指标的字典，键值说明：
                - roe_deducted: 扣非ROE(%)
                - net_profit_growth: 净利润增速(%)
                - revenue_growth: 营收增速(%)
                - gross_margin: 毛利率(%)
                - debt_ratio: 资产负债率(%)
                - is_financial: 是否金融行业
                - ocf_to_net_profit: 经营现金流/净利润
                - pe_percentile_5y: 5年PE分位数(%)

        Returns:
            FactorGroupResult: 基本面评分结果
        """
        factors: list[FactorScore] = []

        # ROE（扣非）评分：满分10分
        roe = stock_data.get("roe_deducted", 0.0)
        roe_score = self._score_roe(roe)
        factors.append(FactorScore("ROE(扣非)", roe_score, 10.0, f"ROE={roe:.2f}%"))

        # 净利润增速评分：满分8分
        np_growth = stock_data.get("net_profit_growth", 0.0)
        np_score = self._score_net_profit_growth(np_growth)
        factors.append(FactorScore("净利润增速", np_score, 8.0, f"增速={np_growth:.2f}%"))

        # 营收增速评分：满分6分
        rev_growth = stock_data.get("revenue_growth", 0.0)
        rev_score = self._score_revenue_growth(rev_growth)
        factors.append(FactorScore("营收增速", rev_score, 6.0, f"增速={rev_growth:.2f}%"))

        # 毛利率评分：满分5分
        gross_margin = stock_data.get("gross_margin", 0.0)
        gm_score = self._score_gross_margin(gross_margin)
        factors.append(FactorScore("毛利率", gm_score, 5.0, f"毛利率={gross_margin:.2f}%"))

        # 资产负债率评分：满分4分（排除金融行业）
        debt_ratio = stock_data.get("debt_ratio", 0.0)
        is_financial = stock_data.get("is_financial", False)
        debt_score = self._score_debt_ratio(debt_ratio, is_financial)
        factors.append(FactorScore("资产负债率", debt_score, 4.0, f"负债率={debt_ratio:.2f}%"))

        # 经营现金流/净利润评分：满分4分
        ocf_ratio = stock_data.get("ocf_to_net_profit", 0.0)
        ocf_score = self._score_ocf_ratio(ocf_ratio)
        factors.append(FactorScore("经营现金流/净利润", ocf_score, 4.0, f"比值={ocf_ratio:.2f}"))

        # PE分位数（5年）评分：满分3分
        pe_pct = stock_data.get("pe_percentile_5y", 50.0)
        pe_score = self._score_pe_percentile(pe_pct)
        factors.append(FactorScore("PE分位数(5年)", pe_score, 3.0, f"分位={pe_pct:.2f}%"))

        total = sum(f.score for f in factors)
        logger.debug(f"基本面评分完成: {total:.2f}/{self.MAX_SCORE}")

        return FactorGroupResult(
            group_name="基本面",
            total_score=total,
            max_score=self.MAX_SCORE,
            factors=factors,
        )

    def _score_roe(self, roe: float) -> float:
        """ROE评分: >=15%满分10分, 10-15%得6分, <10%得0分"""
        if roe >= 15.0:
            return 10.0
        elif roe >= 10.0:
            return 6.0
        else:
            return 0.0

    def _score_net_profit_growth(self, growth: float) -> float:
        """净利润增速评分: >=30%满分8分, 15-30%得4.8分, 0-15%得2.4分, <0%得0分"""
        if growth >= 30.0:
            return 8.0
        elif growth >= 15.0:
            return 4.8
        elif growth >= 0.0:
            return 2.4
        else:
            return 0.0

    def _score_revenue_growth(self, growth: float) -> float:
        """营收增速评分: >=20%满分6分, 10-20%得3.6分, <10%得0分"""
        if growth >= 20.0:
            return 6.0
        elif growth >= 10.0:
            return 3.6
        else:
            return 0.0

    def _score_gross_margin(self, margin: float) -> float:
        """毛利率评分: >=40%满分5分, 25-40%得3分, <25%得1.5分"""
        if margin >= 40.0:
            return 5.0
        elif margin >= 25.0:
            return 3.0
        else:
            return 1.5

    def _score_debt_ratio(self, ratio: float, is_financial: bool) -> float:
        """资产负债率评分: <50%满分4分, 50-65%得2.4分, >65%得0分（排除金融行业）"""
        if is_financial:
            # 金融行业不参与负债率评分，给予中性分数
            logger.debug("金融行业跳过负债率评分，给予中性分2.4")
            return 2.4
        if ratio < 50.0:
            return 4.0
        elif ratio <= 65.0:
            return 2.4
        else:
            return 0.0

    def _score_ocf_ratio(self, ratio: float) -> float:
        """经营现金流/净利润评分: >=1.0满分4分, 0.7-1.0得2.4分, <0.7得0分"""
        if ratio >= 1.0:
            return 4.0
        elif ratio >= 0.7:
            return 2.4
        else:
            return 0.0

    def _score_pe_percentile(self, percentile: float) -> float:
        """PE分位数评分: <30%满分3分, 30-50%得1.8分, 50-70%得0.9分, >70%得0分"""
        if percentile < 30.0:
            return 3.0
        elif percentile < 50.0:
            return 1.8
        elif percentile <= 70.0:
            return 0.9
        else:
            return 0.0


class TechnicalFactorScorer:
    """
    技术面因子评分器（满分30分）

    包含：均线多头排列、MACD金叉、量价关系、RSI、突破形态、
    布林带位置等6个子因子。
    """

    MAX_SCORE: float = 30.0

    def calculate(self, stock_data: dict) -> FactorGroupResult:
        """
        计算技术面综合得分

        Args:
            stock_data: 包含技术指标的字典，键值说明：
                - ma_alignment: 均线多头排列线数(2/3/4)
                - macd_golden_cross: 是否MACD金叉
                - macd_above_zero: MACD是否在零轴上方
                - volume_ratio: 量比(当日成交量/过去N日均量)
                - rsi_14: RSI(14)数值
                - breakout_20d: 是否突破20日高点
                - breakout_10d: 是否突破10日高点
                - bollinger_position: 布林带位置(0-1之间)

        Returns:
            FactorGroupResult: 技术面评分结果
        """
        factors: list[FactorScore] = []

        # 均线多头排列评分（MA5>MA10>MA20>MA60）：满分8分
        ma_lines = stock_data.get("ma_alignment", 0)
        ma_score = self._score_ma_alignment(ma_lines)
        factors.append(FactorScore("均线多头排列", ma_score, 8.0, f"多头线数={ma_lines}"))

        # MACD金叉评分：满分6分
        macd_cross = stock_data.get("macd_golden_cross", False)
        macd_above = stock_data.get("macd_above_zero", False)
        macd_score = self._score_macd(macd_cross, macd_above)
        factors.append(FactorScore("MACD金叉", macd_score, 6.0, f"金叉={macd_cross},零轴上方={macd_above}"))

        # 量价关系评分：满分6分
        vol_ratio = stock_data.get("volume_ratio", 1.0)
        vol_score = self._score_volume_price(vol_ratio)
        factors.append(FactorScore("量价关系", vol_score, 6.0, f"量比={vol_ratio:.2f}"))

        # RSI(14)评分：满分4分
        rsi = stock_data.get("rsi_14", 50.0)
        rsi_score = self._score_rsi(rsi)
        factors.append(FactorScore("RSI(14)", rsi_score, 4.0, f"RSI={rsi:.2f}"))

        # 突破形态评分：满分4分
        break_20d = stock_data.get("breakout_20d", False)
        break_10d = stock_data.get("breakout_10d", False)
        break_score = self._score_breakout(break_20d, break_10d)
        factors.append(FactorScore("突破形态", break_score, 4.0, f"突破20日={break_20d},突破10日={break_10d}"))

        # 布林带位置评分：满分2分
        boll_pos = stock_data.get("bollinger_position", 0.5)
        boll_score = self._score_bollinger(boll_pos)
        factors.append(FactorScore("布林带位置", boll_score, 2.0, f"位置={boll_pos:.2f}"))

        total = sum(f.score for f in factors)
        logger.debug(f"技术面评分完成: {total:.2f}/{self.MAX_SCORE}")

        return FactorGroupResult(
            group_name="技术面",
            total_score=total,
            max_score=self.MAX_SCORE,
            factors=factors,
        )

    def _score_ma_alignment(self, lines: int) -> float:
        """均线多头排列评分: 4线满分8分, 3线得4.8分, 2线得2.4分"""
        if lines >= 4:
            return 8.0
        elif lines == 3:
            return 4.8
        elif lines == 2:
            return 2.4
        else:
            return 0.0

    def _score_macd(self, golden_cross: bool, above_zero: bool) -> float:
        """MACD金叉评分: 零轴上方金叉满分6分, 零轴下方金叉得3分"""
        if not golden_cross:
            return 0.0
        if above_zero:
            return 6.0
        else:
            return 3.0

    def _score_volume_price(self, ratio: float) -> float:
        """量价关系评分: 1.5-3.0满分6分, 1.2-1.5得3.6分, >3.0得2分"""
        if 1.5 <= ratio <= 3.0:
            return 6.0
        elif 1.2 <= ratio < 1.5:
            return 3.6
        elif ratio > 3.0:
            return 2.0
        else:
            return 0.0

    def _score_rsi(self, rsi: float) -> float:
        """RSI评分: 40-60满分4分, 60-70得2.4分, 其他得0分"""
        if 40.0 <= rsi <= 60.0:
            return 4.0
        elif 60.0 < rsi <= 70.0:
            return 2.4
        else:
            return 0.0

    def _score_breakout(self, above_20d: bool, above_10d: bool) -> float:
        """突破形态评分: 突破20日高点满分4分, 突破10日高点得2.4分"""
        if above_20d:
            return 4.0
        elif above_10d:
            return 2.4
        else:
            return 0.0

    def _score_bollinger(self, position: float) -> float:
        """布林带位置评分: 0.3-0.7满分2分, 0-0.3得1分"""
        if 0.3 <= position <= 0.7:
            return 2.0
        elif 0.0 <= position < 0.3:
            return 1.0
        else:
            return 0.0


class SentimentFactorScorer:
    """
    情绪面因子评分器（满分30分）

    包含：主力资金净流入、北向持仓变化、龙虎榜机构买入、
    融资买入变化、大宗交易溢价、股东户数变化等6个子因子。
    """

    MAX_SCORE: float = 30.0

    def calculate(self, stock_data: dict) -> FactorGroupResult:
        """
        计算情绪面综合得分

        Args:
            stock_data: 包含情绪面指标的字典，键值说明：
                - main_capital_inflow_days: 主力资金连续净流入天数
                - northbound_holding_change_5d: 北向5日持仓变化(%)
                - dragon_tiger_inst_net_buy_10d: 龙虎榜10日机构净买入额
                - margin_buy_change_ratio: 融资买入变化/流通市值(%)
                - block_trade_premium_5d: 5日大宗交易溢价率(%)
                - shareholder_count_change: 股东户数变化率(%)，负值表示减少

        Returns:
            FactorGroupResult: 情绪面评分结果
        """
        factors: list[FactorScore] = []

        # 主力资金净流入评分：满分8分
        inflow_days = stock_data.get("main_capital_inflow_days", 0)
        inflow_score = self._score_main_capital(inflow_days)
        factors.append(FactorScore("主力资金净流入", inflow_score, 8.0, f"连续天数={inflow_days}"))

        # 北向持仓变化（5日）评分：满分6分
        north_change = stock_data.get("northbound_holding_change_5d", 0.0)
        north_score = self._score_northbound(north_change)
        factors.append(FactorScore("北向持仓变化(5日)", north_score, 6.0, f"变化={north_change:.2f}%"))

        # 龙虎榜机构买入（10日）评分：满分5分
        dragon_buy = stock_data.get("dragon_tiger_inst_net_buy_10d", 0.0)
        dragon_score = self._score_dragon_tiger(dragon_buy)
        factors.append(FactorScore("龙虎榜机构净买入(10日)", dragon_score, 5.0, f"净买入={dragon_buy:.2f}万"))

        # 融资买入变化/流通市值评分：满分4分
        margin_ratio = stock_data.get("margin_buy_change_ratio", 0.0)
        margin_score = self._score_margin_buy(margin_ratio)
        factors.append(FactorScore("融资买入变化/流通市值", margin_score, 4.0, f"比值={margin_ratio:.4f}%"))

        # 大宗交易溢价（5日）评分：满分3分
        block_premium = stock_data.get("block_trade_premium_5d", 0.0)
        block_score = self._score_block_trade(block_premium)
        factors.append(FactorScore("大宗交易溢价(5日)", block_score, 3.0, f"溢价率={block_premium:.2f}%"))

        # 股东户数变化评分：满分4分
        holder_change = stock_data.get("shareholder_count_change", 0.0)
        holder_score = self._score_shareholder_count(holder_change)
        factors.append(FactorScore("股东户数变化", holder_score, 4.0, f"变化={holder_change:.2f}%"))

        total = sum(f.score for f in factors)
        logger.debug(f"情绪面评分完成: {total:.2f}/{self.MAX_SCORE}")

        return FactorGroupResult(
            group_name="情绪面",
            total_score=total,
            max_score=self.MAX_SCORE,
            factors=factors,
        )

    def _score_main_capital(self, days: int) -> float:
        """主力资金净流入评分: 连续3天以上满分8分, 1-2天得4.8分"""
        if days >= 3:
            return 8.0
        elif days >= 1:
            return 4.8
        else:
            return 0.0

    def _score_northbound(self, change_pct: float) -> float:
        """北向持仓变化评分: >=10%满分6分, 5-10%得3.6分"""
        if change_pct >= 10.0:
            return 6.0
        elif change_pct >= 5.0:
            return 3.6
        else:
            return 0.0

    def _score_dragon_tiger(self, net_buy: float) -> float:
        """龙虎榜机构净买入评分: 净买入>0满分5分"""
        if net_buy > 0:
            return 5.0
        else:
            return 0.0

    def _score_margin_buy(self, ratio: float) -> float:
        """融资买入变化/流通市值评分: >0.5%满分4分, 0.2-0.5%得2.4分"""
        if ratio > 0.5:
            return 4.0
        elif ratio >= 0.2:
            return 2.4
        else:
            return 0.0

    def _score_block_trade(self, premium: float) -> float:
        """大宗交易溢价评分: >0满分3分, >-5%得1.8分"""
        if premium > 0:
            return 3.0
        elif premium > -5.0:
            return 1.8
        else:
            return 0.0

    def _score_shareholder_count(self, change_pct: float) -> float:
        """股东户数变化评分: 减少>=5%满分4分, 减少1-5%得2.4分（负值表示减少）"""
        # change_pct为负值时表示股东户数减少
        decrease = -change_pct
        if decrease >= 5.0:
            return 4.0
        elif decrease >= 1.0:
            return 2.4
        else:
            return 0.0
