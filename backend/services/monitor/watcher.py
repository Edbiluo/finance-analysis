"""
实时盯盘监控服务
轮询行情 → 检测买卖信号 → 推送提醒
"""
import time
from datetime import datetime, time as dtime
from typing import Optional
from loguru import logger

from backend.core.config import settings
from backend.services.data_feed.akshare_feed import AKShareFeed
from backend.services.monitor.signal_detector import SignalDetector, TradeSignal
from backend.services.analysis.sentiment import MarketSentimentAnalyzer


class Notifier:
    """提醒推送（支持控制台/Webhook）"""

    def __init__(self, notify_type: str = "console"):
        self.notify_type = notify_type

    def send(self, message: str) -> None:
        if self.notify_type == "console":
            print(f"\n{'='*60}\n⚡ 盯盘提醒 [{datetime.now().strftime('%H:%M:%S')}]\n{message}\n{'='*60}")
        elif self.notify_type == "dingtalk":
            self._send_dingtalk(message)
        logger.info(f"信号推送: {message[:100]}")

    def _send_dingtalk(self, message: str) -> None:
        import httpx
        webhook = settings.DINGTALK_WEBHOOK
        if not webhook:
            return
        try:
            httpx.post(webhook, json={"msgtype": "text", "text": {"content": message}}, timeout=5)
        except Exception as e:
            logger.error(f"钉钉推送失败: {e}")


class MarketWatcher:
    """
    实时盯盘服务
    盘中按 MONITOR_INTERVAL 轮询，检测自选股的买卖信号
    """

    def __init__(self):
        self.feed = AKShareFeed()
        self.detector = SignalDetector()
        self.sentiment_analyzer = MarketSentimentAnalyzer()
        self.notifier = Notifier(settings.NOTIFY_TYPE)
        self._running = False
        self._watchlist: list[str] = []

    def set_watchlist(self, ts_codes: list[str]) -> None:
        self._watchlist = ts_codes
        logger.info(f"自选股列表已更新: {len(ts_codes)} 只")

    def load_watchlist_from_db(self) -> None:
        """从数据库加载激活的自选股"""
        from backend.core.database import get_db_session
        from backend.models.watchlist import Watchlist
        with get_db_session() as session:
            rows = session.query(Watchlist).filter_by(status="active").all()
            self._watchlist = [r.ts_code for r in rows]
        logger.info(f"从DB加载自选股: {len(self._watchlist)} 只")

    def start(self) -> None:
        """启动盯盘循环（阻塞）"""
        self._running = True
        logger.info(f"盯盘服务启动，轮询间隔 {settings.MONITOR_INTERVAL}s，自选股 {len(self._watchlist)} 只")
        while self._running:
            if self._is_trading_time():
                self._scan_once()
            time.sleep(settings.MONITOR_INTERVAL)

    def stop(self) -> None:
        self._running = False
        logger.info("盯盘服务已停止")

    def _scan_once(self) -> list[TradeSignal]:
        """执行一次全量扫描"""
        if not self._watchlist:
            return []

        logger.debug(f"开始扫描 {len(self._watchlist)} 只自选股...")
        data = {}
        for ts_code in self._watchlist:
            try:
                df = self.feed.get_daily_quotes(ts_code, start_date=None, limit=120)
                if df is not None and not df.empty:
                    data[ts_code] = df
            except Exception as e:
                logger.error(f"获取 {ts_code} 行情失败: {e}")

        signals = self.detector.batch_detect(data)

        for signal in signals:
            msg = self._format_signal_message(signal)
            self.notifier.send(msg)

        return signals

    @staticmethod
    def _format_signal_message(signal: TradeSignal) -> str:
        """格式化信号提醒消息"""
        emoji = "🟢" if signal.signal.value == "买入" else "🔴"
        lines = [
            f"{emoji} {signal.signal.value}信号 [{signal.ts_code}]",
            f"当前价格: {signal.current_price:.2f}",
            f"置信度: {signal.confidence}",
            f"触发条件: {' | '.join(signal.triggers[:3])}",
        ]
        if signal.support:
            lines.append(f"支撑位: {signal.support:.2f}  压力位: {signal.resistance:.2f}")
        lines.append("⚠️ 仅供参考，请结合市场环境自行判断，不构成投资建议")
        return "\n".join(lines)

    @staticmethod
    def _is_trading_time() -> bool:
        """判断是否为交易时段"""
        now = datetime.now()
        if now.weekday() >= 5:
            return False
        t = now.time()
        return dtime(9, 30) <= t <= dtime(11, 30) or dtime(13, 0) <= t <= dtime(15, 0)
