"""短线策略API

提供：
- 策略列表
- 智能推荐
- 回测运行
- 盯盘控制
- 模拟账户
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timedelta, date
from loguru import logger
import pandas as pd

from backend.services.strategy import STRATEGY_REGISTRY
from backend.services.strategy.base import SignalType
from backend.services.strategy.recommender import StrategyRecommender
from backend.services.backtest.short_term_engine import ShortTermBacktestEngine, run_backtest
from backend.services.sim_account.account import SimAccount
from backend.services.data_feed.akshare_feed import AKShareFeed

router = APIRouter(prefix="/api/short-term", tags=["短线策略"])

# 全局实例
data_feed = AKShareFeed()
recommender = StrategyRecommender()
sim_account = SimAccount(initial_capital=100000.0)


# ====== 辅助函数 ======

def _code_to_sina_symbol(stock_code: str) -> str:
    """将纯数字代码转为新浪格式: 600xxx -> sh600xxx, 00xxxx/30xxxx -> sz00xxxx"""
    if stock_code.startswith(('6', '9')):
        return f"sh{stock_code}"
    else:
        return f"sz{stock_code}"


def fetch_daily(stock_code: str, days: int = 60) -> pd.DataFrame:
    """获取最近N天日线数据

    优先使用东财接口，连接失败时自动回退到新浪接口。
    """
    import akshare as ak
    end = date.today()
    start = end - timedelta(days=days + 30)

    # 方案1: 东财接口 (stock_zh_a_hist)
    try:
        df = data_feed.get_stock_daily(stock_code, start_date=start, end_date=end)
        if df is not None and not df.empty:
            col_map = {
                '日期': 'date', '开盘': 'open', '收盘': 'close',
                '最高': 'high', '最低': 'low', '成交量': 'volume', '成交额': 'amount',
            }
            df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'])
            return df.tail(days + 20)
    except Exception:
        pass

    # 方案2: 新浪接口 (stock_zh_a_daily) - 备用
    try:
        sina_symbol = _code_to_sina_symbol(stock_code)
        start_str = start.strftime("%Y%m%d")
        end_str = end.strftime("%Y%m%d")
        df = ak.stock_zh_a_daily(symbol=sina_symbol, start_date=start_str, end_date=end_str, adjust="qfq")
        if df is not None and not df.empty:
            # 新浪返回的列名已经是英文: date, open, high, low, close, volume, amount...
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'])
            # 确保有amount列
            if 'amount' not in df.columns and 'volume' in df.columns:
                df['amount'] = df['volume'] * df['close']
            return df.tail(days + 20)
    except Exception as e:
        logger.error(f"新浪接口也失败: {stock_code}, {e}")

    return pd.DataFrame()


def fetch_realtime(stock_code: str) -> Optional[dict]:
    """获取单只股票实时行情 - 使用新浪实时接口"""
    try:
        import akshare as ak
        sina_symbol = _code_to_sina_symbol(stock_code)
        # stock_zh_a_daily 最新一条就是今天的数据（如果盘中）
        # 更轻量：用 stock_bid_ask_em 获取单只
        df = ak.stock_bid_ask_em(symbol=stock_code)
        if df is not None and not df.empty:
            # 返回格式是 item/value 两列
            data = dict(zip(df['item'], df['value']))
            return {
                'price': float(data.get('最新', 0)),
                'volume': float(data.get('成交量', 0)),
                'amount': float(data.get('成交额', 0)),
            }
    except Exception:
        pass

    # 备用：从日线取最后收盘价
    try:
        df = fetch_daily(stock_code, days=5)
        if not df.empty:
            latest = df.iloc[-1]
            return {
                'price': float(latest['close']),
                'volume': float(latest.get('volume', 0)),
                'amount': float(latest.get('amount', 0)),
            }
    except Exception:
        pass
    return None
    return None


# ====== 请求模型 ======

class BacktestRequest(BaseModel):
    stock_code: str = Field(..., description="股票代码, 如 600570")
    stock_name: str = Field("", description="股票名称")
    strategy_key: str = Field("breakout", description="策略名称")
    days: int = Field(30, description="回测天数")
    initial_capital: float = Field(100000, description="初始资金")


class MonitorRequest(BaseModel):
    stock_codes: List[str] = Field(..., description="盯盘股票代码列表")
    strategy_key: str = Field("breakout", description="使用的策略")


# ====== 策略接口 ======

@router.get("/strategies")
async def list_strategies():
    """获取所有可用策略"""
    strategies = []
    for key, cls in STRATEGY_REGISTRY.items():
        instance = cls()
        info = instance.get_strategy_info()
        info['key'] = key
        strategies.append(info)
    return {"strategies": strategies}


@router.get("/recommend/{stock_code}")
async def recommend_strategy(stock_code: str, stock_name: str = ""):
    """根据股票特征推荐策略

    输入股票代码 → 获取近期数据 → 分析特征 → 推荐最适合的策略
    """
    try:
        # 获取近60天日线数据
        df = fetch_daily(stock_code, days=60)
        if df is None or df.empty:
            raise HTTPException(status_code=404, detail=f"无法获取{stock_code}的行情数据")

        # 推荐策略
        recommendations = recommender.recommend(df, stock_code, stock_name)

        return {
            "stock_code": stock_code,
            "stock_name": stock_name,
            "recommendations": [
                {
                    "strategy_key": key,
                    "strategy_name": STRATEGY_REGISTRY[key]().name,
                    "reason": reason,
                    "score": round(score * 100, 1),
                }
                for key, reason, score in recommendations
            ]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"推荐策略失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ====== 回测接口 ======

@router.post("/backtest")
async def run_backtest_api(req: BacktestRequest):
    """运行策略回测

    对指定股票使用指定策略进行历史回测
    """
    try:
        # 获取历史数据（多取20天给指标预热）
        df = fetch_daily(req.stock_code, days=req.days + 30)
        if df is None or df.empty:
            raise HTTPException(status_code=404, detail=f"无法获取{req.stock_code}的行情数据")

        # 运行回测
        result = run_backtest(
            stock_code=req.stock_code,
            stock_name=req.stock_name,
            strategy_key=req.strategy_key,
            df=df,
            days=req.days,
            initial_capital=req.initial_capital,
        )

        return {
            "success": True,
            "result": {
                "stock_code": result.stock_code,
                "stock_name": result.stock_name,
                "strategy_name": result.strategy_name,
                "start_date": result.start_date,
                "end_date": result.end_date,
                "trading_days": result.trading_days,
                # 三维度
                "trade_count": result.trade_count,
                "win_rate": round(result.win_rate * 100, 1),
                "profit_loss_ratio": round(result.profit_loss_ratio, 2),
                # 收益
                "total_return": round(result.total_return * 100, 2),
                "annualized_return": round(result.annualized_return * 100, 2),
                "max_drawdown": round(result.max_drawdown * 100, 2),
                "sharpe_ratio": round(result.sharpe_ratio, 2),
                # 统计
                "win_trades": result.win_trades,
                "lose_trades": result.lose_trades,
                "avg_win_pct": round(result.avg_win_pct * 100, 2),
                "avg_loss_pct": round(result.avg_loss_pct * 100, 2),
                "avg_holding_days": round(result.avg_holding_days, 1),
                "max_consecutive_wins": result.max_consecutive_wins,
                "max_consecutive_losses": result.max_consecutive_losses,
                # 期望
                "expected_value": round(result.expected_value * 100, 3),
                "monthly_expected_trades": result.monthly_expected_trades,
                "monthly_expected_return": round(result.monthly_expected_return * 100, 2),
                # 评分
                "frequency_score": round(result.frequency_score, 1),
                "winrate_score": round(result.winrate_score, 1),
                "plratio_score": round(result.plratio_score, 1),
                "overall_score": round(result.overall_score, 1),
                # 净值曲线
                "equity_curve": result.equity_curve,
                # 交易记录
                "trades": result.trades,
                # 评价
                "evaluation": result.evaluation,
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"回测失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ====== 模拟账户接口 ======

@router.get("/account")
async def get_account():
    """获取模拟账户信息"""
    return sim_account.get_summary()


@router.get("/account/trades")
async def get_trade_history(limit: int = Query(50, description="返回条数")):
    """获取交易历史"""
    return {"trades": sim_account.get_trade_history(limit)}


@router.post("/account/reset")
async def reset_account():
    """重置模拟账户"""
    sim_account.reset()
    return {"success": True, "message": "账户已重置"}


# ====== 盯盘接口 ======

@router.post("/monitor/scan")
async def auto_scan(stock_codes: List[str], strategy_key: str = "breakout"):
    """全自动盯盘扫描（核心接口）

    完整模拟真实交易逻辑：
    1. 先检查所有持仓 → 触发止盈/止损/信号卖出
    2. 再扫描候选股 → 有买入信号且有空仓位 → 自动买入
    3. 每次仓位10%（1万元），手续费真实计算
    4. 返回本次操作记录

    前端每10秒调用一次，完全无需人工操作。
    """
    actions = []  # 本次扫描的操作记录
    strategy = STRATEGY_REGISTRY[strategy_key]()

    # === 阶段1: 检查所有持仓，看是否需要卖出 ===
    positions_to_sell = []
    for code, pos in list(sim_account.positions.items()):
        try:
            df = fetch_daily(code, days=50)
            if df is None or df.empty:
                continue

            df.attrs['stock_code'] = code
            df.attrs['stock_name'] = pos.stock_name

            realtime_data = fetch_realtime(code)
            current_price = realtime_data['price'] if realtime_data else df['close'].iloc[-1]

            # 更新持仓价格
            sim_account.update_price(code, current_price)

            # T+1检查：只有持有>=1天才能卖
            if pos.holding_days < 1:
                continue

            # 检查卖出信号
            exit_signal = strategy.check_exit(df, pos.avg_cost, pos.holding_days, realtime_data)

            if exit_signal.signal_type == SignalType.SELL:
                positions_to_sell.append((code, current_price, exit_signal.reason))
        except Exception as e:
            logger.error(f"检查持仓{code}失败: {e}")

    # 执行卖出
    for code, price, reason in positions_to_sell:
        pos = sim_account.positions.get(code)
        if not pos:
            continue
        record = sim_account.sell(
            stock_code=code, price=price,
            strategy_name=strategy.name,
            signal_reason=reason, force=True,
        )
        if record:
            actions.append({
                "action": "sell",
                "stock_code": code,
                "stock_name": pos.stock_name,
                "price": round(price, 2),
                "quantity": record.quantity,
                "profit": round(record.profit, 2),
                "profit_pct": round(record.profit_pct * 100, 2),
                "reason": reason,
            })

    # === 阶段2: 扫描候选股，看是否有买入机会 ===
    # 只在有空仓位时扫描
    if sim_account.available_slots > 0:
        for code in stock_codes:
            # 已持仓的不重复买
            if code in sim_account.positions:
                continue
            # 仓位满了就停
            if sim_account.available_slots <= 0:
                break

            try:
                df = fetch_daily(code, days=50)
                if df is None or df.empty:
                    continue

                df.attrs['stock_code'] = code

                realtime_data = fetch_realtime(code)
                current_price = realtime_data['price'] if realtime_data else df['close'].iloc[-1]

                # 价格合理性检查（避免异常数据）
                if current_price <= 0:
                    continue

                # 检查买入信号
                signal = strategy.generate_signal(df, realtime_data)

                if signal.signal_type == SignalType.BUY and signal.confidence >= 0.6:
                    # 自动买入 - 每笔10%仓位
                    quantity = sim_account.calculate_max_quantity(current_price, position_pct=0.1)
                    if quantity >= 100:
                        # 获取股票名称
                        stock_name = signal.stock_name or code
                        record = sim_account.buy(
                            stock_code=code, price=current_price,
                            quantity=quantity, stock_name=stock_name,
                            strategy_name=strategy.name,
                            signal_reason=signal.reason,
                            take_profit_price=signal.suggested_take_profit,
                            stop_loss_price=signal.suggested_stop_loss,
                        )
                        if record:
                            actions.append({
                                "action": "buy",
                                "stock_code": code,
                                "stock_name": stock_name,
                                "price": round(current_price, 2),
                                "quantity": record.quantity,
                                "amount": round(record.amount, 2),
                                "reason": signal.reason,
                                "confidence": round(signal.confidence, 2),
                            })
            except Exception as e:
                logger.error(f"扫描{code}失败: {e}")

    return {
        "scan_time": datetime.now().strftime("%H:%M:%S"),
        "actions": actions,
        "account": sim_account.get_summary(),
    }


@router.get("/monitor/status")
async def monitor_status():
    """获取当前持仓状态（盯盘面板用）"""
    return {
        "account": sim_account.get_summary(),
        "trades": sim_account.get_trade_history(20),
    }

@router.get("/stock/search/{keyword}")
async def search_stock(keyword: str):
    """搜索股票（支持名称或代码）

    轻量搜索：用缓存的代码+名称表匹配，不拉行情数据。
    """
    try:
        global _stock_list_cache
        if _stock_list_cache is None:
            import akshare as ak
            _stock_list_cache = ak.stock_info_a_code_name()

        df = _stock_list_cache
        mask = (
            df['code'].str.contains(keyword, na=False) |
            df['name'].str.contains(keyword, na=False)
        )
        matches = df[mask].head(10)

        results = []
        for _, row in matches.iterrows():
            results.append({
                'code': row['code'],
                'name': row['name'],
                'price': 0,
                'change_pct': 0,
            })

        return {"results": results}
    except Exception as e:
        logger.error(f"搜索股票失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 股票列表缓存（首次搜索时加载，之后秒级响应）
_stock_list_cache = None
