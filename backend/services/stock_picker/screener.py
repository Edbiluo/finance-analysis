"""
股票预筛选过滤器

在多因子评分之前，先剔除不符合基础条件的股票，
减少无效计算并规避高风险标的。
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from loguru import logger


@dataclass
class ScreenResult:
    """筛选结果"""

    passed: list[dict]  # 通过筛选的股票
    excluded: list[dict]  # 被排除的股票（含排除原因）
    total_count: int
    passed_count: int
    excluded_count: int


class StockScreener:
    """
    股票预筛选器

    排除以下类型的股票:
    1. ST/*ST股票
    2. 上市不足60个交易日的股票
    3. 停牌中的股票
    4. 股价低于2元的股票
    5. 商誉/净资产 > 50% 的股票
    6. 大股东质押比例 > 60% 的股票
    7. 连续2年以上亏损的股票
    8. 注册制新股上市不足20个交易日
    """

    # 筛选阈值常量
    MIN_LIST_DAYS: int = 60  # 最低上市天数
    MIN_PRICE: float = 2.0  # 最低股价(元)
    MAX_GOODWILL_RATIO: float = 0.50  # 最大商誉/净资产比例
    MAX_PLEDGE_RATIO: float = 0.60  # 最大大股东质押比例
    MAX_LOSS_YEARS: int = 2  # 最大连续亏损年数
    MIN_REG_NEW_DAYS: int = 20  # 注册制新股最低上市天数

    def __init__(
        self,
        min_list_days: int = 60,
        min_price: float = 2.0,
        max_goodwill_ratio: float = 0.50,
        max_pledge_ratio: float = 0.60,
        max_loss_years: int = 2,
        min_reg_new_days: int = 20,
    ) -> None:
        """
        初始化筛选器，允许自定义阈值

        Args:
            min_list_days: 最低上市天数
            min_price: 最低股价（元）
            max_goodwill_ratio: 商誉/净资产上限
            max_pledge_ratio: 大股东质押比例上限
            max_loss_years: 连续亏损年数上限
            min_reg_new_days: 注册制新股最低上市天数
        """
        self.MIN_LIST_DAYS = min_list_days
        self.MIN_PRICE = min_price
        self.MAX_GOODWILL_RATIO = max_goodwill_ratio
        self.MAX_PLEDGE_RATIO = max_pledge_ratio
        self.MAX_LOSS_YEARS = max_loss_years
        self.MIN_REG_NEW_DAYS = min_reg_new_days

    def screen(self, stock_list: list[dict]) -> ScreenResult:
        """
        执行预筛选，剔除不合格股票

        Args:
            stock_list: 股票数据列表，每条记录需包含以下字段：
                - stock_code: str, 股票代码
                - stock_name: str, 股票名称
                - is_st: bool, 是否ST股
                - list_days: int, 上市交易日数
                - is_suspended: bool, 是否停牌
                - current_price: float, 当前股价
                - goodwill_to_equity: float, 商誉/净资产比例(0-1)
                - major_holder_pledge_ratio: float, 大股东质押比例(0-1)
                - consecutive_loss_years: int, 连续亏损年数
                - is_registration_new: bool, 是否注册制新股
                - reg_list_days: int, 注册制新股上市天数（仅注册制新股需要）

        Returns:
            ScreenResult: 包含通过和排除两个列表的筛选结果
        """
        logger.info(f"开始预筛选，输入股票数量: {len(stock_list)}")

        passed: list[dict] = []
        excluded: list[dict] = []

        for stock in stock_list:
            exclude_reason = self._check_exclusion(stock)
            if exclude_reason:
                stock_with_reason = {**stock, "exclude_reason": exclude_reason}
                excluded.append(stock_with_reason)
                logger.debug(
                    f"[{stock.get('stock_code', 'UNKNOWN')}]"
                    f"{stock.get('stock_name', '')} 被排除: {exclude_reason}"
                )
            else:
                passed.append(stock)

        result = ScreenResult(
            passed=passed,
            excluded=excluded,
            total_count=len(stock_list),
            passed_count=len(passed),
            excluded_count=len(excluded),
        )

        logger.info(
            f"预筛选完成: 总计{result.total_count}只, "
            f"通过{result.passed_count}只, "
            f"排除{result.excluded_count}只"
        )

        return result

    def _check_exclusion(self, stock: dict) -> Optional[str]:
        """
        检查单只股票是否应被排除

        按优先级逐条检查，返回首个命中的排除原因；
        若全部通过则返回None。

        Args:
            stock: 单只股票数据

        Returns:
            排除原因字符串，或None表示通过
        """
        stock_code = stock.get("stock_code", "")
        stock_name = stock.get("stock_name", "")

        # 规则1: 排除ST股票
        if stock.get("is_st", False):
            return "ST股票"

        # 规则2: 排除上市不足60个交易日的股票
        list_days = stock.get("list_days", 0)
        if list_days < self.MIN_LIST_DAYS:
            return f"上市不足{self.MIN_LIST_DAYS}个交易日(仅{list_days}天)"

        # 规则3: 排除停牌股票
        if stock.get("is_suspended", False):
            return "停牌中"

        # 规则4: 排除股价低于2元的股票
        price = stock.get("current_price", 0.0)
        if price < self.MIN_PRICE:
            return f"股价低于{self.MIN_PRICE}元(当前{price:.2f}元)"

        # 规则5: 排除商誉/净资产 > 50%的股票
        goodwill_ratio = stock.get("goodwill_to_equity", 0.0)
        if goodwill_ratio > self.MAX_GOODWILL_RATIO:
            return f"商誉/净资产过高({goodwill_ratio:.1%}>{self.MAX_GOODWILL_RATIO:.0%})"

        # 规则6: 排除大股东质押比例 > 60%的股票
        pledge_ratio = stock.get("major_holder_pledge_ratio", 0.0)
        if pledge_ratio > self.MAX_PLEDGE_RATIO:
            return f"大股东质押比例过高({pledge_ratio:.1%}>{self.MAX_PLEDGE_RATIO:.0%})"

        # 规则7: 排除连续2年以上亏损的股票
        loss_years = stock.get("consecutive_loss_years", 0)
        if loss_years >= self.MAX_LOSS_YEARS:
            return f"连续亏损{loss_years}年(阈值{self.MAX_LOSS_YEARS}年)"

        # 规则8: 排除注册制新股上市不足20个交易日
        if stock.get("is_registration_new", False):
            reg_days = stock.get("reg_list_days", 0)
            if reg_days < self.MIN_REG_NEW_DAYS:
                return f"注册制新股上市不足{self.MIN_REG_NEW_DAYS}天(仅{reg_days}天)"

        return None

    def screen_dataframe(self, df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        DataFrame模式的预筛选接口，适用于大批量数据处理

        Args:
            df: 包含股票数据的DataFrame，列名需匹配screen()方法的字段要求

        Returns:
            tuple: (通过筛选的DataFrame, 被排除的DataFrame)
        """
        logger.info(f"DataFrame预筛选开始，输入行数: {len(df)}")

        stock_list = df.to_dict("records")
        result = self.screen(stock_list)

        passed_df = pd.DataFrame(result.passed)
        excluded_df = pd.DataFrame(result.excluded)

        return passed_df, excluded_df

    def get_exclusion_summary(self, excluded: list[dict]) -> pd.DataFrame:
        """
        生成排除原因统计摘要

        Args:
            excluded: 被排除的股票列表（含exclude_reason字段）

        Returns:
            pd.DataFrame: 按排除原因分组的统计表
        """
        if not excluded:
            return pd.DataFrame(columns=["排除原因", "数量", "占比"])

        reasons = [s.get("exclude_reason", "未知") for s in excluded]
        summary = pd.Series(reasons).value_counts().reset_index()
        summary.columns = ["排除原因", "数量"]
        summary["占比"] = (summary["数量"] / len(excluded) * 100).round(2).astype(str) + "%"

        logger.info(f"排除原因统计:\n{summary.to_string(index=False)}")
        return summary
