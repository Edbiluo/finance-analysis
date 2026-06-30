"""
FastAPI 应用入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from backend.core.config import settings
from backend.core.database import init_db
from backend.core.logger import setup_logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    setup_logger()
    init_db()
    # TODO: 启动定时任务调度器
    yield
    # 关闭时
    # TODO: 停止定时任务调度器


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="A股量化盯盘交易AI系统 - 数据监测/智能选股/策略回测/自动交易",
    lifespan=lifespan,
)

# CORS配置（允许前端跨域）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


# 注册路由
from backend.api.stock import router as stock_router
from backend.api.picker import router as picker_router
from backend.api.backtest import router as backtest_router
from backend.api.short_term import router as short_term_router
app.include_router(stock_router,   prefix="/api/v1/stock",   tags=["股票数据"])
app.include_router(picker_router,  prefix="/api/v1/picker",  tags=["智能选股"])
app.include_router(backtest_router,prefix="/api/v1/backtest",tags=["策略回测"])
app.include_router(short_term_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
    )
