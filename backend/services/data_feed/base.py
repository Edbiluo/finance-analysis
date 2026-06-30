"""
数据源抽象基类

定义所有数据源必须实现的接口方法，包括：
- 股票日线/实时行情
- 财务数据
- 北向资金流向
- 龙虎榜数据
- 融资融券数据
- 大宗交易数据
- 股东数据
"""

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Optional

import pandas as pd


class DataFeedBase(ABC):
    """数据源抽象基类，所有数据源实现必须继承此类"""

    # ==================== 股票行情数据 ====================

    @abstractmethod
    def get_stock_daily(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """
        获取股票日K线数据

        Args:
            symbol: 股票代码，如 "000001"
            start_date: 开始日期，默认为None表示从最早开始
            end_date: 结束日期，默认为None表示到最新
            adjust: 复权类型，qfq-前复权，hfq-后复权，空字符串-不复权

        Returns:
            DataFrame 包含: 日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额, 振幅, 涨跌幅, 涨跌额, 换手率
        """
        ...

    @abstractmethod
    def get_stock_realtime(
        self,
        symbols: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        """
        获取股票实时行情数据

        Args:
            symbols: 股票代码列表，默认为None表示获取全部A股实时行情

        Returns:
            DataFrame 包含: 代码, 名称, 最新价, 涨跌幅, 涨跌额, 成交量, 成交额, 振幅, 最高, 最低, 今开, 昨收, 换手率等
        """
        ...

    # ==================== 财务数据 ====================

    @abstractmethod
    def get_financial_indicator(
        self,
        symbol: str,
    ) -> pd.DataFrame:
        """
        获取股票财务分析指标数据

        Args:
            symbol: 股票代码，如 "000001"

        Returns:
            DataFrame 包含: 报告期, 每股收益, 净利润, 营业收入, ROE, 毛利率, 净利率等财务指标
        """
        ...

    # ==================== 北向资金 ====================

    @abstractmethod
    def get_north_flow(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取北向资金净流入数据（沪股通+深股通）

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            DataFrame 包含: 日期, 沪股通净流入, 深股通净流入, 北向合计净流入
        """
        ...

    @abstractmethod
    def get_north_hold_stock(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取北向资金持股数据（个股维度）

        Args:
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            DataFrame 包含: 日期, 股票代码, 股票名称, 持股数量, 持股市值, 持股占流通股比例
        """
        ...

    # ==================== 龙虎榜数据 ====================

    @abstractmethod
    def get_dragon_tiger_list(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取龙虎榜详情数据

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            DataFrame 包含: 日期, 代码, 名称, 上榜原因, 买入额, 卖出额, 净买入额, 营业部等
        """
        ...

    # ==================== 融资融券数据 ====================

    @abstractmethod
    def get_margin_detail(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取个股融资融券明细数据

        Args:
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            DataFrame 包含: 日期, 融资余额, 融资买入额, 融资偿还额, 融券余量, 融券卖出量, 融券偿还量等
        """
        ...

    # ==================== 大宗交易数据 ====================

    @abstractmethod
    def get_block_trade(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取大宗交易数据（买卖营业部统计）

        Args:
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            DataFrame 包含: 日期, 代码, 名称, 成交价, 成交量, 成交额, 折溢价率, 买方营业部, 卖方营业部
        """
        ...

    # ==================== 股东数据 ====================

    @abstractmethod
    def get_shareholder_data(
        self,
        symbol: str,
    ) -> pd.DataFrame:
        """
        获取股东户数及持股集中度数据

        Args:
            symbol: 股票代码

        Returns:
            DataFrame 包含: 报告日期, 股东户数, 户均持股数, 户均持股金额, 股东户数变化比例等
        """
        ...
