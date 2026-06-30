"""
数据更新调度器

基于 APScheduler 实现定时数据更新任务：
- 盘前 8:30 全量更新（财务数据、股东数据等低频数据）
- 盘后 15:30 日线更新（日K线、北向资金、龙虎榜、融资融券、大宗交易）
- 盘中每30秒 实时行情刷新

采用增量更新策略：记录上次更新时间，仅拉取新增数据，避免重复请求。
"""

from datetime import date, datetime, timedelta
from typing import Optional

import pandas as pd
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger

from backend.services.data_feed.akshare_feed import AKShareFeed


class DataUpdater:
    """
    数据更新调度器

    管理所有定时数据更新任务，支持增量更新逻辑。
    通过记录每类数据的最后更新时间来实现增量拉取。
    """

    def __init__(
        self,
        feed: Optional[AKShareFeed] = None,
        watchlist: Optional[list[str]] = None,
    ) -> None:
        """
        初始化数据更新调度器

        Args:
            feed: 数据源实例，默认使用 AKShareFeed
            watchlist: 自选股列表，默认为空
        """
        self.feed: AKShareFeed = feed or AKShareFeed()
        self.watchlist: list[str] = watchlist or []

        # 调度器实例
        self.scheduler: BackgroundScheduler = BackgroundScheduler(
            timezone="Asia/Shanghai"
        )

        # 记录各类数据的最后更新时间，用于增量更新判断
        self._last_update: dict[str, datetime] = {
            "daily_kline": datetime.min,
            "realtime_quote": datetime.min,
            "financial_indicator": datetime.min,
            "north_flow": datetime.min,
            "dragon_tiger": datetime.min,
            "margin_detail": datetime.min,
            "block_trade": datetime.min,
            "shareholder": datetime.min,
        }

        # 实时行情缓存
        self._realtime_cache: Optional[pd.DataFrame] = None

        logger.info("数据更新调度器初始化完成")

    # ==================== 调度器控制 ====================

    def start(self) -> None:
        """启动调度器，注册所有定时任务"""
        # 盘前全量更新：每个交易日 8:30 执行
        self.scheduler.add_job(
            func=self._pre_market_update,
            trigger=CronTrigger(
                hour=8,
                minute=30,
                day_of_week="mon-fri",
            ),
            id="pre_market_update",
            name="盘前全量更新",
            replace_existing=True,
        )

        # 盘后日线更新：每个交易日 15:30 执行
        self.scheduler.add_job(
            func=self._post_market_update,
            trigger=CronTrigger(
                hour=15,
                minute=30,
                day_of_week="mon-fri",
            ),
            id="post_market_update",
            name="盘后日线更新",
            replace_existing=True,
        )

        # 盘中实时行情：交易时段每30秒刷新
        self.scheduler.add_job(
            func=self._intraday_realtime_update,
            trigger=IntervalTrigger(seconds=30),
            id="intraday_realtime",
            name="盘中实时行情",
            replace_existing=True,
        )

        self.scheduler.start()
        logger.info("数据更新调度器已启动，注册任务: 盘前全量(8:30), 盘后日线(15:30), 实时行情(30s)")

    def stop(self) -> None:
        """停止调度器"""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("数据更新调度器已停止")

    def set_watchlist(self, symbols: list[str]) -> None:
        """
        设置自选股列表

        Args:
            symbols: 股票代码列表
        """
        self.watchlist = symbols
        logger.info(f"自选股列表已更新, 共 {len(symbols)} 只: {symbols[:5]}...")

    # ==================== 增量更新判断 ====================

    def _need_update(self, data_type: str, interval_hours: int = 24) -> bool:
        """
        判断是否需要更新数据

        通过对比上次更新时间和当前时间，确定是否需要重新拉取。

        Args:
            data_type: 数据类型标识
            interval_hours: 最小更新间隔（小时）

        Returns:
            True 表示需要更新
        """
        last = self._last_update.get(data_type, datetime.min)
        elapsed = datetime.now() - last

        if elapsed > timedelta(hours=interval_hours):
            return True

        logger.debug(f"数据 [{data_type}] 距上次更新仅 {elapsed}, 跳过更新")
        return False

    def _mark_updated(self, data_type: str) -> None:
        """
        标记数据已更新

        Args:
            data_type: 数据类型标识
        """
        self._last_update[data_type] = datetime.now()

    def _is_trading_time(self) -> bool:
        """
        判断当前是否为交易时段

        交易时段：周一至周五 9:30-11:30, 13:00-15:00
        """
        now = datetime.now()

        # 周末不交易
        if now.weekday() >= 5:
            return False

        current_time = now.time()
        from datetime import time as dtime

        # 上午交易时段 9:30 - 11:30
        morning_start = dtime(9, 30)
        morning_end = dtime(11, 30)

        # 下午交易时段 13:00 - 15:00
        afternoon_start = dtime(13, 0)
        afternoon_end = dtime(15, 0)

        if morning_start <= current_time <= morning_end:
            return True
        if afternoon_start <= current_time <= afternoon_end:
            return True

        return False

    # ==================== 盘前全量更新 ====================

    def _pre_market_update(self) -> None:
        """
        盘前全量更新（8:30 执行）

        更新内容：财务指标、股东数据等低频数据
        这些数据变动频率低，每天盘前更新一次即可。
        """
        logger.info("===== 开始盘前全量更新 =====")

        if not self.watchlist:
            logger.warning("自选股列表为空，跳过盘前更新")
            return

        # 更新财务指标数据
        if self._need_update("financial_indicator", interval_hours=24):
            self._update_financial_indicators()

        # 更新股东数据
        if self._need_update("shareholder", interval_hours=24):
            self._update_shareholder_data()

        logger.info("===== 盘前全量更新完成 =====")

    def _update_financial_indicators(self) -> None:
        """批量更新自选股财务指标"""
        logger.info(f"开始更新财务指标, 共 {len(self.watchlist)} 只股票")
        success_count = 0

        for symbol in self.watchlist:
            try:
                df = self.feed.get_financial_indicator(symbol=symbol)
                if not df.empty:
                    # TODO: 存入数据库
                    success_count += 1
            except Exception as e:
                logger.error(f"更新财务指标失败: symbol={symbol}, 错误={e}")

        self._mark_updated("financial_indicator")
        logger.info(f"财务指标更新完成: 成功={success_count}, 总数={len(self.watchlist)}")

    def _update_shareholder_data(self) -> None:
        """批量更新股东户数数据"""
        logger.info(f"开始更新股东数据, 共 {len(self.watchlist)} 只股票")
        success_count = 0

        for symbol in self.watchlist:
            try:
                df = self.feed.get_shareholder_data(symbol=symbol)
                if not df.empty:
                    # TODO: 存入数据库
                    success_count += 1
            except Exception as e:
                logger.error(f"更新股东数据失败: symbol={symbol}, 错误={e}")

        self._mark_updated("shareholder")
        logger.info(f"股东数据更新完成: 成功={success_count}, 总数={len(self.watchlist)}")

    # ==================== 盘后日线更新 ====================

    def _post_market_update(self) -> None:
        """
        盘后日线更新（15:30 执行）

        更新内容：日K线、北向资金、龙虎榜、融资融券、大宗交易
        收盘后拉取当日数据，增量追加到历史数据中。
        """
        logger.info("===== 开始盘后日线更新 =====")

        today = date.today()

        # 更新日K线数据
        if self._need_update("daily_kline", interval_hours=4):
            self._update_daily_kline(target_date=today)

        # 更新北向资金流向
        if self._need_update("north_flow", interval_hours=4):
            self._update_north_flow(target_date=today)

        # 更新龙虎榜数据
        if self._need_update("dragon_tiger", interval_hours=4):
            self._update_dragon_tiger(target_date=today)

        # 更新融资融券数据
        if self._need_update("margin_detail", interval_hours=4):
            self._update_margin_detail(target_date=today)

        # 更新大宗交易数据
        if self._need_update("block_trade", interval_hours=4):
            self._update_block_trade(target_date=today)

        logger.info("===== 盘后日线更新完成 =====")

    def _update_daily_kline(self, target_date: date) -> None:
        """
        增量更新日K线数据

        仅获取上次更新后的新增数据。
        """
        logger.info(f"开始更新日K线, 目标日期={target_date}")
        success_count = 0

        # 计算增量起始日期（上次更新日期的下一天）
        last_update = self._last_update["daily_kline"]
        if last_update == datetime.min:
            # 首次更新，拉取最近60个交易日
            start_date = target_date - timedelta(days=90)
        else:
            start_date = last_update.date() + timedelta(days=1)

        for symbol in self.watchlist:
            try:
                df = self.feed.get_stock_daily(
                    symbol=symbol,
                    start_date=start_date,
                    end_date=target_date,
                )
                if not df.empty:
                    # TODO: 增量写入数据库
                    success_count += 1
            except Exception as e:
                logger.error(f"更新日K线失败: symbol={symbol}, 错误={e}")

        self._mark_updated("daily_kline")
        logger.info(f"日K线更新完成: 成功={success_count}, 总数={len(self.watchlist)}")

    def _update_north_flow(self, target_date: date) -> None:
        """增量更新北向资金流向数据"""
        logger.info("开始更新北向资金数据")

        try:
            df = self.feed.get_north_flow(
                start_date=target_date,
                end_date=target_date,
            )
            if not df.empty:
                # TODO: 写入数据库
                self._mark_updated("north_flow")
                logger.info(f"北向资金数据更新成功, 记录数={len(df)}")
            else:
                logger.warning("北向资金数据为空（可能非交易日）")
        except Exception as e:
            logger.error(f"更新北向资金数据失败: 错误={e}")

    def _update_dragon_tiger(self, target_date: date) -> None:
        """增量更新龙虎榜数据"""
        logger.info(f"开始更新龙虎榜数据: date={target_date}")

        try:
            df = self.feed.get_dragon_tiger_list(
                start_date=target_date,
                end_date=target_date,
            )
            if not df.empty:
                # TODO: 写入数据库
                self._mark_updated("dragon_tiger")
                logger.info(f"龙虎榜数据更新成功, 记录数={len(df)}")
            else:
                logger.warning("龙虎榜数据为空（可能非交易日或当日无上榜）")
        except Exception as e:
            logger.error(f"更新龙虎榜数据失败: 错误={e}")

    def _update_margin_detail(self, target_date: date) -> None:
        """增量更新融资融券数据"""
        logger.info(f"开始更新融资融券数据, 共 {len(self.watchlist)} 只股票")
        success_count = 0

        for symbol in self.watchlist:
            try:
                df = self.feed.get_margin_detail(
                    symbol=symbol,
                    start_date=target_date,
                    end_date=target_date,
                )
                if not df.empty:
                    # TODO: 增量写入数据库
                    success_count += 1
            except Exception as e:
                logger.error(f"更新融资融券失败: symbol={symbol}, 错误={e}")

        self._mark_updated("margin_detail")
        logger.info(f"融资融券更新完成: 成功={success_count}, 总数={len(self.watchlist)}")

    def _update_block_trade(self, target_date: date) -> None:
        """增量更新大宗交易数据"""
        logger.info(f"开始更新大宗交易数据, 共 {len(self.watchlist)} 只股票")
        success_count = 0

        for symbol in self.watchlist:
            try:
                df = self.feed.get_block_trade(
                    symbol=symbol,
                    start_date=target_date,
                    end_date=target_date,
                )
                if not df.empty:
                    # TODO: 增量写入数据库
                    success_count += 1
            except Exception as e:
                logger.error(f"更新大宗交易失败: symbol={symbol}, 错误={e}")

        self._mark_updated("block_trade")
        logger.info(f"大宗交易更新完成: 成功={success_count}, 总数={len(self.watchlist)}")

    # ==================== 盘中实时更新 ====================

    def _intraday_realtime_update(self) -> None:
        """
        盘中实时行情更新（每30秒执行）

        仅在交易时段内执行，获取自选股的实时行情并缓存。
        """
        # 非交易时段跳过
        if not self._is_trading_time():
            return

        try:
            if not self.watchlist:
                return

            df = self.feed.get_stock_realtime(symbols=self.watchlist)

            if not df.empty:
                self._realtime_cache = df
                self._mark_updated("realtime_quote")
                logger.debug(f"实时行情已刷新, 股票数={len(df)}")

        except Exception as e:
            logger.error(f"实时行情更新失败: 错误={e}")

    # ==================== 公开接口 ====================

    def get_realtime_cache(self) -> Optional[pd.DataFrame]:
        """
        获取最新的实时行情缓存

        Returns:
            最近一次获取的实时行情 DataFrame，如果未初始化则返回 None
        """
        return self._realtime_cache

    def get_last_update_time(self, data_type: str) -> Optional[datetime]:
        """
        获取指定数据类型的最后更新时间

        Args:
            data_type: 数据类型标识

        Returns:
            最后更新时间，未更新过则返回 None
        """
        ts = self._last_update.get(data_type)
        if ts and ts != datetime.min:
            return ts
        return None

    def force_update(self, update_type: str = "all") -> None:
        """
        强制立即执行更新（不受增量判断限制）

        Args:
            update_type: 更新类型
                - "all": 全部更新
                - "pre_market": 盘前全量
                - "post_market": 盘后日线
                - "realtime": 实时行情
        """
        logger.info(f"强制执行更新: type={update_type}")

        # 重置对应的更新时间标记，使增量判断通过
        if update_type in ("all", "pre_market"):
            self._last_update["financial_indicator"] = datetime.min
            self._last_update["shareholder"] = datetime.min
            self._pre_market_update()

        if update_type in ("all", "post_market"):
            self._last_update["daily_kline"] = datetime.min
            self._last_update["north_flow"] = datetime.min
            self._last_update["dragon_tiger"] = datetime.min
            self._last_update["margin_detail"] = datetime.min
            self._last_update["block_trade"] = datetime.min
            self._post_market_update()

        if update_type in ("all", "realtime"):
            self._last_update["realtime_quote"] = datetime.min
            self._intraday_realtime_update()
