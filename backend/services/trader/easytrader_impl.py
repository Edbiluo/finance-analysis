"""
EasyTrader 交易接口实现

基于 easytrader 库实现的实盘交易接口，支持华泰、银河、国金等券商。

╔══════════════════════════════════════════════════════════════════════════════╗
║  ⚠️  风险警告 / RISK WARNING                                               ║
║                                                                            ║
║  本模块仅供学习和研究使用，不构成任何投资建议。                                    ║
║  自动化交易存在重大风险，包括但不限于：                                           ║
║  - 程序错误可能导致意外的大额亏损                                               ║
║  - 网络延迟可能导致委托失败或成交价格偏差                                         ║
║  - 市场极端行情下可能无法及时止损                                               ║
║  - 券商接口变更可能导致程序异常                                                 ║
║                                                                            ║
║  使用本模块进行实盘交易，所有风险由使用者自行承担。                                  ║
║  请务必在充分理解代码逻辑和市场风险后再使用。                                      ║
║  建议先使用模拟盘充分测试后再考虑实盘。                                           ║
║                                                                            ║
║  This module is for EDUCATIONAL and RESEARCH purposes only.                ║
║  Automated trading carries significant risks. Use at your own risk.        ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import time
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Optional

from loguru import logger

from .base import (
    Balance,
    BaseTrader,
    Order,
    OrderDirection,
    OrderResult,
    OrderStatus,
    Position,
    Trade,
)

# 支持的券商类型
SUPPORTED_BROKERS = {
    "ht": "华泰证券",
    "yh": "银河证券",
    "gj": "国金证券",
}

# 重试配置
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 2.0


def retry_on_failure(max_retries: int = MAX_RETRIES, delay: float = RETRY_DELAY_SECONDS):
    """
    网络失败重试装饰器

    Args:
        max_retries: 最大重试次数
        delay: 重试间隔（秒）
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception: Optional[Exception] = None
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except (ConnectionError, TimeoutError, OSError) as e:
                    last_exception = e
                    logger.warning(
                        f"[重试] {func.__name__} 第{attempt}次执行失败: {e}, "
                        f"{'将在{}秒后重试'.format(delay) if attempt < max_retries else '已达最大重试次数'}"
                    )
                    if attempt < max_retries:
                        time.sleep(delay)
                except Exception as e:
                    # 非网络错误直接抛出，不重试
                    logger.error(f"[错误] {func.__name__} 执行异常(非网络错误): {e}")
                    raise
            # 所有重试均失败
            logger.error(f"[失败] {func.__name__} 重试{max_retries}次后仍失败")
            raise last_exception  # type: ignore
        return wrapper
    return decorator


class EasyTraderImpl(BaseTrader):
    """
    EasyTrader 实盘交易实现

    ⚠️ 风险警告：本类直接操作实盘账户，所有交易操作均为真实交易！
    请确保在充分测试和理解风险后使用。

    支持券商：
        - ht: 华泰证券
        - yh: 银河证券
        - gj: 国金证券
    """

    def __init__(self, broker: str, config_path: str):
        """
        初始化交易接口

        Args:
            broker: 券商类型 ("ht", "yh", "gj")
            config_path: 登录配置文件路径（包含账号密码等信息）

        Raises:
            ValueError: 不支持的券商类型
            FileNotFoundError: 配置文件不存在
        """
        if broker not in SUPPORTED_BROKERS:
            raise ValueError(
                f"不支持的券商类型: {broker}, 支持的类型: {list(SUPPORTED_BROKERS.keys())}"
            )

        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        self._broker = broker
        self._broker_name = SUPPORTED_BROKERS[broker]
        self._config_path = config_path
        self._trader: Any = None
        self._connected = False

        logger.info(f"[初始化] 券商: {self._broker_name} ({broker}), 配置: {config_path}")

        # ⚠️ 风险提示：连接实盘账户
        logger.warning("⚠️ 风险提示: 正在连接实盘交易账户，所有操作均为真实交易！")
        self._connect()

    def _connect(self) -> None:
        """连接券商交易客户端"""
        try:
            import easytrader

            # 创建对应券商的交易对象
            self._trader = easytrader.use(self._broker)
            # 使用配置文件登录
            self._trader.prepare(self._config_path)
            self._connected = True
            logger.info(f"[连接成功] 已连接{self._broker_name}交易客户端")
        except ImportError:
            logger.error("[错误] 未安装 easytrader 库，请执行: pip install easytrader")
            raise
        except Exception as e:
            logger.error(f"[连接失败] 连接{self._broker_name}失败: {e}")
            self._connected = False
            raise

    def _ensure_connected(self) -> None:
        """确保已连接到券商客户端"""
        if not self._connected or self._trader is None:
            raise ConnectionError(f"未连接到{self._broker_name}交易客户端，请先调用连接方法")

    @retry_on_failure()
    def buy(self, stock_code: str, price: float, amount: int) -> OrderResult:
        """
        买入股票

        ⚠️ 注意：此操作将提交真实买入委托！

        Args:
            stock_code: 股票代码
            price: 委托价格
            amount: 委托数量（必须为100的整数倍）
        """
        self._ensure_connected()

        # 基础校验：委托数量必须为100的整数倍（A股规则：一手=100股）
        if amount <= 0 or amount % 100 != 0:
            logger.error(f"[买入失败] 委托数量必须为100的整数倍, 当前: {amount}")
            return OrderResult(
                order_id="",
                stock_code=stock_code,
                direction=OrderDirection.BUY,
                price=price,
                amount=amount,
                status=OrderStatus.REJECTED,
                success=False,
                message="委托数量必须为100的整数倍",
            )

        logger.info(f"[买入] 股票: {stock_code}, 价格: {price}, 数量: {amount}股")

        try:
            # 调用 easytrader 买入接口
            result = self._trader.buy(stock_code, price=price, amount=amount)
            order_id = str(result.get("entrust_no", ""))

            logger.info(f"[买入成功] 委托编号: {order_id}")
            return OrderResult(
                order_id=order_id,
                stock_code=stock_code,
                direction=OrderDirection.BUY,
                price=price,
                amount=amount,
                status=OrderStatus.SUBMITTED,
                success=True,
                message="委托已提交",
            )
        except Exception as e:
            logger.error(f"[买入失败] {stock_code}: {e}")
            return OrderResult(
                order_id="",
                stock_code=stock_code,
                direction=OrderDirection.BUY,
                price=price,
                amount=amount,
                status=OrderStatus.REJECTED,
                success=False,
                message=str(e),
            )

    @retry_on_failure()
    def sell(self, stock_code: str, price: float, amount: int) -> OrderResult:
        """
        卖出股票

        ⚠️ 注意：此操作将提交真实卖出委托！

        Args:
            stock_code: 股票代码
            price: 委托价格
            amount: 委托数量
        """
        self._ensure_connected()

        if amount <= 0:
            logger.error(f"[卖出失败] 委托数量必须大于0, 当前: {amount}")
            return OrderResult(
                order_id="",
                stock_code=stock_code,
                direction=OrderDirection.SELL,
                price=price,
                amount=amount,
                status=OrderStatus.REJECTED,
                success=False,
                message="委托数量必须大于0",
            )

        logger.info(f"[卖出] 股票: {stock_code}, 价格: {price}, 数量: {amount}股")

        try:
            result = self._trader.sell(stock_code, price=price, amount=amount)
            order_id = str(result.get("entrust_no", ""))

            logger.info(f"[卖出成功] 委托编号: {order_id}")
            return OrderResult(
                order_id=order_id,
                stock_code=stock_code,
                direction=OrderDirection.SELL,
                price=price,
                amount=amount,
                status=OrderStatus.SUBMITTED,
                success=True,
                message="委托已提交",
            )
        except Exception as e:
            logger.error(f"[卖出失败] {stock_code}: {e}")
            return OrderResult(
                order_id="",
                stock_code=stock_code,
                direction=OrderDirection.SELL,
                price=price,
                amount=amount,
                status=OrderStatus.REJECTED,
                success=False,
                message=str(e),
            )

    @retry_on_failure()
    def cancel_order(self, order_id: str) -> bool:
        """
        撤销委托

        Args:
            order_id: 委托编号
        """
        self._ensure_connected()
        logger.info(f"[撤单] 委托编号: {order_id}")

        try:
            self._trader.cancel_entrust(order_id)
            logger.info(f"[撤单成功] 委托编号: {order_id}")
            return True
        except Exception as e:
            logger.error(f"[撤单失败] 委托编号 {order_id}: {e}")
            return False

    @retry_on_failure()
    def get_positions(self) -> list[Position]:
        """获取当前持仓列表"""
        self._ensure_connected()
        logger.debug("[查询] 获取持仓信息")

        try:
            raw_positions = self._trader.position
            positions: list[Position] = []

            for item in raw_positions:
                pos = Position(
                    stock_code=str(item.get("证券代码", "")),
                    stock_name=str(item.get("证券名称", "")),
                    total_amount=int(item.get("股票余额", 0)),
                    available_amount=int(item.get("可用余额", 0)),
                    frozen_amount=int(item.get("冻结数量", 0)),
                    cost_price=float(item.get("成本价", 0.0)),
                    current_price=float(item.get("市价", item.get("当前价", 0.0))),
                    market_value=float(item.get("市值", 0.0)),
                    profit=float(item.get("盈亏", item.get("浮动盈亏", 0.0))),
                    profit_ratio=float(item.get("盈亏比例", item.get("收益率", 0.0))) / 100.0
                    if item.get("盈亏比例", item.get("收益率", 0)) != 0
                    else 0.0,
                )
                positions.append(pos)

            logger.info(f"[持仓] 共 {len(positions)} 只股票")
            return positions
        except Exception as e:
            logger.error(f"[查询失败] 获取持仓异常: {e}")
            raise

    @retry_on_failure()
    def get_balance(self) -> Balance:
        """获取账户资金信息"""
        self._ensure_connected()
        logger.debug("[查询] 获取账户资金")

        try:
            raw_balance = self._trader.balance
            # easytrader 返回列表或字典，取第一条
            if isinstance(raw_balance, list):
                raw_balance = raw_balance[0] if raw_balance else {}

            balance = Balance(
                total_assets=float(raw_balance.get("总资产", 0.0)),
                available_cash=float(raw_balance.get("可用金额", raw_balance.get("可用资金", 0.0))),
                frozen_cash=float(raw_balance.get("冻结资金", 0.0)),
                market_value=float(raw_balance.get("股票市值", raw_balance.get("证券市值", 0.0))),
                total_profit=float(raw_balance.get("总盈亏", 0.0)),
                today_profit=float(raw_balance.get("当日盈亏", 0.0)),
                today_profit_ratio=float(raw_balance.get("当日盈亏比例", 0.0)) / 100.0
                if raw_balance.get("当日盈亏比例", 0) != 0
                else 0.0,
            )

            logger.info(
                f"[资金] 总资产: {balance.total_assets:.2f}, "
                f"可用: {balance.available_cash:.2f}, "
                f"市值: {balance.market_value:.2f}"
            )
            return balance
        except Exception as e:
            logger.error(f"[查询失败] 获取资金异常: {e}")
            raise

    @retry_on_failure()
    def get_today_trades(self) -> list[Trade]:
        """获取当日成交记录"""
        self._ensure_connected()
        logger.debug("[查询] 获取当日成交")

        try:
            raw_trades = self._trader.today_trades
            trades: list[Trade] = []

            for item in raw_trades:
                trade = Trade(
                    trade_id=str(item.get("成交编号", "")),
                    order_id=str(item.get("委托编号", item.get("合同编号", ""))),
                    stock_code=str(item.get("证券代码", "")),
                    stock_name=str(item.get("证券名称", "")),
                    direction=OrderDirection.BUY
                    if "买" in str(item.get("操作", item.get("买卖标志", "")))
                    else OrderDirection.SELL,
                    price=float(item.get("成交价格", 0.0)),
                    amount=int(item.get("成交数量", 0)),
                    trade_amount=float(item.get("成交金额", 0.0)),
                    commission=float(item.get("佣金", item.get("手续费", 0.0))),
                    stamp_tax=float(item.get("印花税", 0.0)),
                    transfer_fee=float(item.get("过户费", 0.0)),
                )
                trades.append(trade)

            logger.info(f"[成交] 当日共 {len(trades)} 笔成交")
            return trades
        except Exception as e:
            logger.error(f"[查询失败] 获取成交记录异常: {e}")
            raise

    @retry_on_failure()
    def get_today_orders(self) -> list[Order]:
        """获取当日委托记录"""
        self._ensure_connected()
        logger.debug("[查询] 获取当日委托")

        try:
            raw_orders = self._trader.today_entrusts
            orders: list[Order] = []

            # 状态映射
            status_map = {
                "已成": OrderStatus.FILLED,
                "已报": OrderStatus.SUBMITTED,
                "部成": OrderStatus.PARTIAL_FILLED,
                "已撤": OrderStatus.CANCELLED,
                "废单": OrderStatus.REJECTED,
                "未报": OrderStatus.PENDING,
            }

            for item in raw_orders:
                raw_status = str(item.get("备注", item.get("状态说明", item.get("委托状态", ""))))
                status = OrderStatus.PENDING
                for key, val in status_map.items():
                    if key in raw_status:
                        status = val
                        break

                order = Order(
                    order_id=str(item.get("委托编号", item.get("合同编号", ""))),
                    stock_code=str(item.get("证券代码", "")),
                    stock_name=str(item.get("证券名称", "")),
                    direction=OrderDirection.BUY
                    if "买" in str(item.get("操作", item.get("买卖标志", "")))
                    else OrderDirection.SELL,
                    price=float(item.get("委托价格", 0.0)),
                    amount=int(item.get("委托数量", 0)),
                    filled_amount=int(item.get("成交数量", 0)),
                    filled_price=float(item.get("成交价格", item.get("成交均价", 0.0))),
                    status=status,
                )
                orders.append(order)

            logger.info(f"[委托] 当日共 {len(orders)} 笔委托")
            return orders
        except Exception as e:
            logger.error(f"[查询失败] 获取委托记录异常: {e}")
            raise

    @property
    def is_connected(self) -> bool:
        """是否已连接"""
        return self._connected

    @property
    def broker_name(self) -> str:
        """券商名称"""
        return self._broker_name
