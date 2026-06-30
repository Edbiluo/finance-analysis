"""
沪深300 + 中证500 股票池数据初始化
拉取股票基础信息 + 近1年日线历史行情
"""
import sys
import time
import os
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# 确保 data 目录存在
(ROOT / "data").mkdir(exist_ok=True)

import akshare as ak
import pandas as pd
from loguru import logger
from sqlalchemy.orm import Session

from backend.core.database import init_db, SessionLocal
from backend.models.stock_basic import StockBasic
from backend.models.stock_daily import StockDaily


# ======================== 配置 ========================
START_DATE = (date.today() - timedelta(days=365)).strftime("%Y%m%d")
END_DATE = date.today().strftime("%Y%m%d")
REQUEST_DELAY = 0.6   # 每只股票请求间隔（秒），避免被封
RETRY_TIMES = 3       # 失败重试次数
# ======================================================


def get_index_stocks(index_code: str, index_name: str) -> list[str]:
    """获取指数成分股代码列表"""
    logger.info(f"获取{index_name}成分股...")
    try:
        if index_code == "000300":
            df = ak.index_stock_cons_weight_csindex(symbol="000300")
            codes = df["成分券代码"].tolist()
        elif index_code == "000905":
            df = ak.index_stock_cons_weight_csindex(symbol="000905")
            codes = df["成分券代码"].tolist()
        else:
            df = ak.index_stock_cons(symbol=index_code)
            codes = df["品种代码"].tolist()
        logger.info(f"  {index_name}: {len(codes)} 只")
        return codes
    except Exception as e:
        logger.error(f"获取{index_name}成分股失败: {e}")
        return []


def save_stock_basic(codes: list[str], db: Session) -> int:
    """保存股票基础信息"""
    logger.info("拉取全市场股票基础信息...")
    try:
        df = ak.stock_info_a_code_name()
        code_to_name = dict(zip(df["code"].tolist(), df["name"].tolist()))
    except Exception as e:
        logger.error(f"获取股票名称失败: {e}")
        code_to_name = {}

    saved = 0
    for code in codes:
        ts_code = f"{code}.SH" if code.startswith("6") else f"{code}.SZ"
        existing = db.query(StockBasic).filter_by(ts_code=ts_code).first()
        if existing:
            continue
        stock = StockBasic(
            ts_code=ts_code,
            symbol=code,
            name=code_to_name.get(code, code),
            market="SH" if code.startswith("6") else "SZ",
            status="L",
        )
        db.add(stock)
        saved += 1

    db.commit()
    logger.info(f"  新增股票基础信息: {saved} 只")
    return saved


def fetch_daily_history(code: str, retry: int = RETRY_TIMES) -> pd.DataFrame | None:
    """拉取单只股票日线历史"""
    for attempt in range(retry):
        try:
            df = ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date=START_DATE,
                end_date=END_DATE,
                adjust="qfq",
            )
            if df is not None and not df.empty:
                return df
        except Exception as e:
            if attempt == retry - 1:
                logger.warning(f"  {code} 拉取失败(已重试{retry}次): {e}")
            else:
                time.sleep(1)
    return None


def save_daily_data(code: str, df: pd.DataFrame, db: Session) -> int:
    """保存日线数据到数据库（增量，不重复插入）"""
    ts_code = f"{code}.SH" if code.startswith("6") else f"{code}.SZ"

    # 查询已有最新日期
    from sqlalchemy import func
    latest = db.query(func.max(StockDaily.trade_date)).filter_by(ts_code=ts_code).scalar()

    col_map = {
        "日期": "trade_date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "vol",
        "成交额": "amount",
        "涨跌幅": "pct_chg",
    }
    df = df.rename(columns=col_map)

    saved = 0
    for _, row in df.iterrows():
        try:
            trade_date = pd.to_datetime(row["trade_date"]).date()
            if latest and trade_date <= latest:
                continue
            daily = StockDaily(
                ts_code=ts_code,
                trade_date=trade_date,
                open=float(row.get("open", 0)),
                high=float(row.get("high", 0)),
                low=float(row.get("low", 0)),
                close=float(row.get("close", 0)),
                vol=float(row.get("vol", 0)),
                amount=float(row.get("amount", 0)),
                pct_chg=float(row.get("pct_chg", 0)),
            )
            db.add(daily)
            saved += 1
        except Exception:
            continue

    if saved > 0:
        db.commit()
    return saved


def main():
    logger.info("=" * 60)
    logger.info("  A股量化系统 - 沪深300+中证500 数据初始化")
    logger.info(f"  数据区间: {START_DATE} ~ {END_DATE}")
    logger.info("=" * 60)

    # 初始化数据库
    init_db()
    db = SessionLocal()

    try:
        # Step 1: 获取成分股
        hs300 = get_index_stocks("000300", "沪深300")
        zz500 = get_index_stocks("000905", "中证500")

        # 合并去重
        all_codes = list(set(hs300 + zz500))
        logger.info(f"\n合并后总计: {len(all_codes)} 只（沪深300∪中证500）")

        # Step 2: 保存股票基础信息
        save_stock_basic(all_codes, db)

        # Step 3: 拉取历史行情
        logger.info(f"\n开始拉取历史行情（{START_DATE}~{END_DATE}）...")
        logger.info(f"预计耗时约 {len(all_codes) * REQUEST_DELAY / 60:.0f} 分钟")

        total_rows = 0
        success = 0
        failed_codes = []

        for i, code in enumerate(all_codes, 1):
            df = fetch_daily_history(code)
            if df is not None:
                rows = save_daily_data(code, df, db)
                total_rows += rows
                success += 1
            else:
                failed_codes.append(code)

            # 进度日志（每50只打印一次）
            if i % 50 == 0 or i == len(all_codes):
                pct = i / len(all_codes) * 100
                logger.info(f"  进度: {i}/{len(all_codes)} ({pct:.0f}%) | "
                            f"成功:{success} 失败:{len(failed_codes)} | "
                            f"入库:{total_rows}行")

            time.sleep(REQUEST_DELAY)

        # 汇总
        logger.info("\n" + "=" * 60)
        logger.info(f"  完成! 成功:{success} 只，失败:{len(failed_codes)} 只")
        logger.info(f"  共入库 {total_rows:,} 条日线数据")
        if failed_codes:
            logger.warning(f"  失败列表: {failed_codes[:20]}...")
        logger.info("=" * 60)

    finally:
        db.close()


if __name__ == "__main__":
    main()
