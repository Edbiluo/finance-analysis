"""
数据库引擎和Session管理
"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session, DeclarativeBase
from contextlib import contextmanager
from typing import Generator

from backend.core.config import settings


class Base(DeclarativeBase):
    """所有 ORM 模型的基类"""
    pass


# 创建引擎（SQLite需要特殊配置）
engine = create_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    # SQLite特有配置
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
    pool_pre_ping=True,
)

# SQLite启用WAL模式和外键（性能优化）
if "sqlite" in settings.DATABASE_URL:
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=-64000")  # 64MB cache
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI依赖注入用的数据库session生成器"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """业务代码用的上下文管理器"""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db():
    """初始化数据库（创建所有表）"""
    # 导入所有模型确保注册到 Base.metadata
    import backend.models.stock_basic  # noqa: F401
    import backend.models.stock_daily  # noqa: F401
    import backend.models.financial_data  # noqa: F401
    import backend.models.stock_score  # noqa: F401
    import backend.models.backtest_record  # noqa: F401
    import backend.models.watchlist  # noqa: F401
    import backend.models.trade_order  # noqa: F401
    import backend.models.market_sentiment  # noqa: F401

    Base.metadata.create_all(bind=engine)
