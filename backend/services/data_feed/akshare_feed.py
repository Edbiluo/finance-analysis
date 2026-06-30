"""
AKShare 数据源实现

基于 AKShare 开源库实现数据获取接口，覆盖A股日线行情、实时行情、
财务指标、北向资金、龙虎榜、融资融券、大宗交易等数据。
"""

from datetime import date, datetime
from typing import Optional

import akshare as ak
import pandas as pd
from loguru import logger

from backend.services.data_feed.base import DataFeedBase


class AKShareFeed(DataFeedBase):
    """AKShare 数据源实现类"""

    def __init__(self) -> None:
        """初始化 AKShare 数据源"""
        logger.info("AKShare 数据源初始化完成")

    # ==================== 股票行情数据 ====================

    def get_stock_daily(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """
        获取股票日K线数据

        使用 akshare 的 stock_zh_a_hist 接口获取东方财富日线数据。
        """
        try:
            # 格式化日期参数
            start_str = start_date.strftime("%Y%m%d") if start_date else "19700101"
            end_str = end_date.strftime("%Y%m%d") if end_date else datetime.now().strftime("%Y%m%d")

            logger.debug(f"获取日K线数据: symbol={symbol}, start={start_str}, end={end_str}, adjust={adjust}")

            # 调用 akshare 接口获取日线数据
            df = ak.stock_zh_a_hist(
                symbol=symbol,
                period="daily",
                start_date=start_str,
                end_date=end_str,
                adjust=adjust,
            )

            if df.empty:
                logger.warning(f"日K线数据为空: symbol={symbol}")
                return pd.DataFrame()

            logger.info(f"获取日K线数据成功: symbol={symbol}, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取日K线数据失败: symbol={symbol}, 错误={e}")
            return pd.DataFrame()

    def get_stock_realtime(
        self,
        symbols: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        """
        获取股票实时行情数据

        使用 akshare 的 stock_zh_a_spot_em 接口获取东方财富全A股实时行情。
        如果指定了股票代码列表，则筛选对应个股数据。
        """
        try:
            logger.debug("获取A股实时行情数据")

            # 获取全部A股实时行情
            df = ak.stock_zh_a_spot_em()

            if df.empty:
                logger.warning("实时行情数据为空")
                return pd.DataFrame()

            # 如果指定了股票代码列表，进行筛选
            if symbols:
                df = df[df["代码"].isin(symbols)]
                logger.debug(f"筛选股票: {symbols}, 结果记录数={len(df)}")

            logger.info(f"获取实时行情成功, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取实时行情数据失败: 错误={e}")
            return pd.DataFrame()

    # ==================== 财务数据 ====================

    def get_financial_indicator(
        self,
        symbol: str,
    ) -> pd.DataFrame:
        """
        获取股票财务分析指标

        使用 akshare 的 stock_financial_analysis_indicator 接口
        获取每股收益、净利润、ROE等核心财务指标。
        """
        try:
            logger.debug(f"获取财务指标数据: symbol={symbol}")

            # 调用 akshare 财务分析指标接口
            df = ak.stock_financial_analysis_indicator(symbol=symbol)

            if df.empty:
                logger.warning(f"财务指标数据为空: symbol={symbol}")
                return pd.DataFrame()

            logger.info(f"获取财务指标成功: symbol={symbol}, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取财务指标失败: symbol={symbol}, 错误={e}")
            return pd.DataFrame()

    # ==================== 北向资金 ====================

    def get_north_flow(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取北向资金净流入数据

        使用 akshare 的 stock_hsgt_north_net_flow_in_em 接口
        获取沪股通和深股通的北向资金净流入合计数据。
        """
        try:
            logger.debug("获取北向资金净流入数据")

            # 获取北向资金净流入数据（东方财富）
            df = ak.stock_hsgt_north_net_flow_in_em(symbol="北向")

            if df.empty:
                logger.warning("北向资金数据为空")
                return pd.DataFrame()

            # 按日期筛选
            if "日期" in df.columns:
                df["日期"] = pd.to_datetime(df["日期"])
                if start_date:
                    df = df[df["日期"] >= pd.Timestamp(start_date)]
                if end_date:
                    df = df[df["日期"] <= pd.Timestamp(end_date)]

            logger.info(f"获取北向资金数据成功, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取北向资金数据失败: 错误={e}")
            return pd.DataFrame()

    def get_north_hold_stock(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取北向资金持股数据（个股维度）

        使用 akshare 的 stock_hsgt_hold_stock_em 接口
        获取北向资金对个股的持股数量和市值数据。
        """
        try:
            logger.debug(f"获取北向持股数据: symbol={symbol}")

            # 获取沪股通+深股通持股数据
            # indicator 参数: "沪股通持股" 或 "深股通持股"
            # 根据股票代码前缀判断属于沪市还是深市
            if symbol.startswith(("60", "68")):
                indicator = "沪股通持股"
            else:
                indicator = "深股通持股"

            df = ak.stock_hsgt_hold_stock_em(
                market=indicator,
                indicator="个股排行",
            )

            if df.empty:
                logger.warning(f"北向持股数据为空: symbol={symbol}")
                return pd.DataFrame()

            # 筛选指定股票
            if "代码" in df.columns:
                df = df[df["代码"] == symbol]

            # 按日期筛选
            if "日期" in df.columns:
                df["日期"] = pd.to_datetime(df["日期"])
                if start_date:
                    df = df[df["日期"] >= pd.Timestamp(start_date)]
                if end_date:
                    df = df[df["日期"] <= pd.Timestamp(end_date)]

            logger.info(f"获取北向持股数据成功: symbol={symbol}, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取北向持股数据失败: symbol={symbol}, 错误={e}")
            return pd.DataFrame()

    # ==================== 龙虎榜数据 ====================

    def get_dragon_tiger_list(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取龙虎榜详情数据

        使用 akshare 的 stock_lhb_detail_em 接口
        获取龙虎榜上榜个股的买卖营业部及金额详情。
        """
        try:
            # 默认获取最近交易日的龙虎榜
            query_date = end_date if end_date else date.today()
            date_str = query_date.strftime("%Y%m%d")

            logger.debug(f"获取龙虎榜数据: date={date_str}")

            # 获取龙虎榜详情
            df = ak.stock_lhb_detail_em(start_date=date_str, end_date=date_str)

            if df.empty:
                logger.warning(f"龙虎榜数据为空: date={date_str}")
                return pd.DataFrame()

            # 如果指定了日期范围，逐日获取并合并
            if start_date and end_date and start_date < end_date:
                start_str = start_date.strftime("%Y%m%d")
                end_str = end_date.strftime("%Y%m%d")
                df = ak.stock_lhb_detail_em(start_date=start_str, end_date=end_str)

            logger.info(f"获取龙虎榜数据成功, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取龙虎榜数据失败: 错误={e}")
            return pd.DataFrame()

    # ==================== 融资融券数据 ====================

    def get_margin_detail(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取个股融资融券明细数据

        使用 akshare 的 stock_margin_detail_em 接口
        获取个股的融资融券余额及交易数据。
        """
        try:
            logger.debug(f"获取融资融券数据: symbol={symbol}")

            # 获取个股融资融券明细（东方财富）
            df = ak.stock_margin_detail_em(symbol=symbol)

            if df.empty:
                logger.warning(f"融资融券数据为空: symbol={symbol}")
                return pd.DataFrame()

            # 按日期筛选
            if "日期" in df.columns:
                df["日期"] = pd.to_datetime(df["日期"])
                if start_date:
                    df = df[df["日期"] >= pd.Timestamp(start_date)]
                if end_date:
                    df = df[df["日期"] <= pd.Timestamp(end_date)]

            logger.info(f"获取融资融券数据成功: symbol={symbol}, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取融资融券数据失败: symbol={symbol}, 错误={e}")
            return pd.DataFrame()

    # ==================== 大宗交易数据 ====================

    def get_block_trade(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        获取大宗交易数据（买卖营业部统计）

        使用 akshare 的 stock_dzjy_mchtj 接口
        获取大宗交易的成交价、成交量及营业部信息。
        """
        try:
            logger.debug(f"获取大宗交易数据: symbol={symbol}")

            # 获取大宗交易-每日明细统计
            df = ak.stock_dzjy_mchtj(symbol="近一月")

            if df.empty:
                logger.warning(f"大宗交易数据为空: symbol={symbol}")
                return pd.DataFrame()

            # 筛选指定股票
            if "代码" in df.columns:
                df = df[df["代码"] == symbol]
            elif "证券代码" in df.columns:
                df = df[df["证券代码"] == symbol]

            # 按日期筛选
            date_col = None
            for col in ["日期", "交易日期"]:
                if col in df.columns:
                    date_col = col
                    break

            if date_col:
                df[date_col] = pd.to_datetime(df[date_col])
                if start_date:
                    df = df[df[date_col] >= pd.Timestamp(start_date)]
                if end_date:
                    df = df[df[date_col] <= pd.Timestamp(end_date)]

            logger.info(f"获取大宗交易数据成功: symbol={symbol}, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取大宗交易数据失败: symbol={symbol}, 错误={e}")
            return pd.DataFrame()

    # ==================== 股东数据 ====================

    def get_shareholder_data(
        self,
        symbol: str,
    ) -> pd.DataFrame:
        """
        获取股东户数及持股集中度数据

        使用 akshare 获取股东户数变化、户均持股等数据，
        用于分析筹码集中度变化趋势。
        """
        try:
            logger.debug(f"获取股东数据: symbol={symbol}")

            # 获取股东户数数据
            df = ak.stock_zh_a_gdhs(symbol=symbol)

            if df.empty:
                logger.warning(f"股东数据为空: symbol={symbol}")
                return pd.DataFrame()

            logger.info(f"获取股东数据成功: symbol={symbol}, 记录数={len(df)}")
            return df

        except Exception as e:
            logger.error(f"获取股东数据失败: symbol={symbol}, 错误={e}")
            return pd.DataFrame()
