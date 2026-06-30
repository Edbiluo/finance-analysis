# 项目结构 · A股量化盯盘交易系统
更新时间: 2026-06-29 · 初始化全量扫描

## 进度总览
- ✅ 完成: 52 个文件
- 🔄 进行中: 5 个文件
- 📋 待开发: 2 个文件
- 当前 sprint: 项目初始化阶段，核心服务层已完成，API层部分接口待对接因子数据

---

## README.md
**状态**: ✅ 完成
**功能**: 项目总说明文档，介绍系统技术栈（FastAPI+Vue3+AKShare+SQLite）、功能模块（选股/分析/回测/风控）、快速启动流程和每日自动化任务时间表。
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## quant_rules.md
**状态**: ✅ 完成
**功能**: 系统核心业务规则参考文档，定义多因子选股评分体系（基本面40分+技术面30分+情绪面30分）、基本面排雷清单、技术面买卖信号判定规则、市场情绪评分方法、回测评判标准和完整风控规则。整个后端 services 层的业务实现均以本文档为准。
**对外接口**: 内部使用
**被谁依赖**: 无（作为规则原始文档供开发参考）
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## promt.md
**状态**: ✅ 完成
**功能**: 开发过程中的 AI 提示词和开发说明记录文档，内部项目管理使用。
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/main.py
**状态**: ✅ 完成
**功能**: FastAPI 应用入口，创建应用实例并配置 CORS 跨域（允许 localhost:5173 和 3000），通过 lifespan 钩子在启动时初始化日志和数据库，注册 /api/v1/stock 和 /api/v1/picker 两个路由前缀，提供根路径和健康检查端点。
**对外接口**: `app`（FastAPI 实例），`GET /`, `GET /health`
**被谁依赖**: `scripts/start_backend.bat`, `scripts/start_backend.sh`
**关键依赖**: `backend/core/config.py`, `backend/core/database.py`, `backend/core/logger.py`, `backend/api/stock.py`, `backend/api/picker.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/core/config.py
**状态**: ✅ 完成
**功能**: 基于 pydantic-settings 的全局配置类，从 .env 文件读取所有系统参数，包含数据库路径、AKShare/Tushare 数据源配置、easytrader 券商账户信息、风控参数（单票仓位25%上限/单日亏损3%限制/每日最多3笔买入/固定止损7%）、盯盘轮询间隔10秒、钉钉/微信 Webhook、日志目录和 FastAPI 端口配置。
**对外接口**: `settings`（Settings 实例，全局单例）
**被谁依赖**: `backend/core/database.py`, `backend/core/logger.py`, `backend/services/monitor/watcher.py`, `backend/services/trader/risk_control.py`
**关键依赖**: 无（读取环境变量）
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/core/database.py
**状态**: ✅ 完成
**功能**: SQLAlchemy 数据库引擎和 Session 管理，针对 SQLite 启用 WAL 模式和 64MB 缓存提升并发性能，提供两种 Session 获取方式：`get_db()` 供 FastAPI 依赖注入使用，`get_db_session()` 作为上下文管理器供业务代码使用，`init_db()` 导入所有模型并一次性创建全部数据表。
**对外接口**: `engine`, `SessionLocal`, `get_db()`, `get_db_session()`, `init_db()`, `Base`
**被谁依赖**: `backend/main.py`, `backend/api/stock.py`, `backend/api/picker.py`, `backend/services/analysis/sentiment.py`, `backend/services/monitor/watcher.py`, `backend/models/base.py`
**关键依赖**: `backend/core/config.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/core/logger.py
**状态**: ✅ 完成
**功能**: 基于 Loguru 的全局日志配置，区分四个输出目标：带颜色的控制台输出、按日轮转保留30天的通用日志、保留60天的错误日志、保留1年的交易专用日志（通过 extra 字段 filter 区分）。导出 `trade_logger` 供交易模块专用。
**对外接口**: `setup_logger()`, `trade_logger`
**被谁依赖**: `backend/main.py`
**关键依赖**: `backend/core/config.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/core/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/api/stock.py
**状态**: ✅ 完成
**功能**: 股票数据 REST API 路由，提供五个端点：全市场股票列表查询、个股日线行情（限500条）、个股基本面体检报告（调用 FundamentalAnalyzer）、个股技术面信号分析（调用 TechnicalAnalyzer）、今日市场情绪评分（调用 MarketSentimentAnalyzer 并存库）。注册到 /api/v1/stock 前缀。
**对外接口**: `router`（APIRouter），`GET /list`, `GET /{ts_code}/daily`, `GET /{ts_code}/fundamental`, `GET /{ts_code}/technical`, `GET /sentiment/today`
**被谁依赖**: `backend/main.py`
**关键依赖**: `backend/services/data_feed/akshare_feed.py`, `backend/services/analysis/fundamental.py`, `backend/services/analysis/technical.py`, `backend/services/analysis/sentiment.py`, `backend/core/database.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/api/picker.py
**状态**: 🔄 进行中
**功能**: 智能选股 REST API 路由，提供两个端点：`/screen` 执行多因子选股返回 Top N 结果（当前已完成预筛选步骤，因子数据对接标注 TODO 待完成），`/score/{ts_code}` 查询单只股票的历史评分记录。注册到 /api/v1/picker 前缀。
**对外接口**: `router`（APIRouter），`GET /screen`, `GET /score/{ts_code}`
**被谁依赖**: `backend/main.py`
**关键依赖**: `backend/services/stock_picker/screener.py`, `backend/services/stock_picker/scorer.py`, `backend/core/database.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/api/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/base.py
**状态**: ✅ 完成
**功能**: 所有 ORM 模型的抽象基类，继承 SQLAlchemy Base，提供自增主键 id、自动填充的 create_time 和 update_time 两个审计字段，所有业务模型通过继承此类获得统一的 id 和时间戳字段。
**对外接口**: `BaseModel`（抽象类）, `Base`（SQLAlchemy declarative base）
**被谁依赖**: `backend/models/stock_basic.py`, `backend/models/stock_daily.py`, `backend/models/financial_data.py`, `backend/models/stock_score.py`, `backend/models/backtest_record.py`, `backend/models/watchlist.py`, `backend/models/trade_order.py`
**关键依赖**: `backend/core/database.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/stock_basic.py
**状态**: ✅ 完成
**功能**: 股票基础信息 ORM 模型（stock_basic 表），存储全市场股票的静态属性：代码（含交易所后缀）、名称、地区、行业、市场类型、上市/退市日期、是否沪深港通、总股本/流通股本、上市状态（L/D/P）。在 ts_code、symbol、industry、market 字段建有索引。
**对外接口**: `StockBasic`
**被谁依赖**: `backend/api/stock.py`, `backend/api/picker.py`, `backend/core/database.py`
**关键依赖**: `backend/models/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/stock_daily.py
**状态**: ✅ 完成
**功能**: 日线行情 ORM 模型（stock_daily 表），存储每日 OHLCV 行情（开高低收/成交量/成交额/换手率）及预计算技术指标（MA5/10/20/60、均量、MACD DIF/DEA/柱状、RSI14、布林三轨），避免每次请求重复计算。在 ts_code、trade_date 和联合唯一索引上建有索引。
**对外接口**: `StockDaily`
**被谁依赖**: `backend/core/database.py`
**关键依赖**: `backend/models/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/financial_data.py
**状态**: ✅ 完成
**功能**: 财务数据 ORM 模型（financial_data 表），按季度/年度存储每只股票的核心财务指标：盈利类（ROE/扣非ROE/净利润/营收/毛利率/净利率）、资产负债类（负债率/商誉/净资产）、现金流类（经营CF/自由CF/CF质量比）、估值类（PE/PB/PS/市值），支持基本面分析服务查询。
**对外接口**: `FinancialData`
**被谁依赖**: `backend/core/database.py`
**关键依赖**: `backend/models/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/stock_score.py
**状态**: ✅ 完成
**功能**: 多因子选股评分 ORM 模型（stock_score 表），按日期记录每只股票三大维度的细化评分：基本面（ROE/净利润增速/营收增速/毛利率/负债率/现金流/PE分位共7项，满分40）、技术面（均线/MACD/量价/RSI/突破/布林共6项，满分30）、情绪面（主力/北向/龙虎榜/融资/大宗/筹码共6项，满分30），以及综合总分、排名和推荐等级。在 total_score 和 rank 字段建有索引支持快速排名查询。
**对外接口**: `StockScore`
**被谁依赖**: `backend/api/picker.py`, `backend/core/database.py`
**关键依赖**: `backend/models/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/market_sentiment.py
**状态**: ✅ 完成
**功能**: 市场情绪记录 ORM 模型（market_sentiment 表），按交易日存储当日情绪指标：涨跌家数/涨跌停数量/北向资金净流入（当日和5日累计）/融资余额及变化率，以及经计算模型输出的综合情绪评分（0-100）和建议仓位比例。每日唯一索引防止重复插入。
**对外接口**: `MarketSentiment`
**被谁依赖**: `backend/services/analysis/sentiment.py`, `backend/core/database.py`
**关键依赖**: `backend/models/base.py`（注：此文件直接继承 Base 而非 BaseModel）
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/backtest_record.py
**状态**: ✅ 完成
**功能**: 回测记录 ORM 模型（backtest_record 表），持久化每次回测的完整结果：策略名称/版本、起止日期、策略参数（JSON）、初始/最终资金、收益类指标（年化收益/总收益/超额收益）、风险类指标（最大回撤/夏普/Calmar/Sortino/波动率）、交易统计（总笔数/胜率/盈亏比/平均持仓天数）以及综合评分和结论。
**对外接口**: `BacktestRecord`
**被谁依赖**: `backend/core/database.py`
**关键依赖**: `backend/models/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/watchlist.py
**状态**: ✅ 完成
**功能**: 自选盯盘股票 ORM 模型（watchlist 表），管理用户的自选股清单，存储监控条件（JSON 格式，支持价格突破/放量/均线金叉等类型）、触发次数和最近触发信息、目标买入价/止损价/计划仓位/入选理由等交易参考信息，通过 status 字段控制监控状态（active/paused/triggered/expired）。
**对外接口**: `Watchlist`
**被谁依赖**: `backend/services/monitor/watcher.py`, `backend/core/database.py`
**关键依赖**: `backend/models/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/trade_order.py
**状态**: ✅ 完成
**功能**: 交易订单记录 ORM 模型（trade_order 表），完整记录每笔委托的生命周期：方向（买/卖）、订单类型（限价/市价）、委托/成交价格和数量、成交金额和手续费、订单状态流转（pending→submitted→filled）、关联的策略名称和信号来源、风控检查结果（JSON），以及券商返回的订单号。
**对外接口**: `TradeOrder`
**被谁依赖**: `backend/core/database.py`
**关键依赖**: `backend/models/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/models/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/schemas/__init__.py
**状态**: 📋 待开发
**功能**: Pydantic 数据校验模型包，当前为空文件，计划存放 API 请求/响应的 Pydantic Schema 定义（如选股请求参数、分析报告响应格式等），供 FastAPI 端点做入参校验和输出序列化。
**对外接口**: 内部使用，无导出
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/analysis/fundamental.py
**状态**: ✅ 完成
**功能**: 个股基本面分析服务，严格对应 quant_rules.md 第2部分规则，对单只股票执行9项指标体检并输出三级判定（SAFE/WARNING/DANGER）。排雷类：商誉/净资产比（>50%危险）、大股东质押率（>60%危险）、应收账款增速/营收增速倍数（>2倍危险）、资产负债率（>80%危险，跳过金融）；盈利类：扣非ROE（<=0危险）、净利润增速（<0警告）、毛利率（<20%警告）；现金流：经营CF/净利润（<0危险）；估值：PE历史5年分位（>90%危险）。任意一项 DANGER 则 can_buy=False 禁止买入。
**对外接口**: `FundamentalAnalyzer`, `FundamentalReport`, `CheckItem`, `Level`
**被谁依赖**: `backend/api/stock.py`
**关键依赖**: 无内部项目依赖（输入为 dict，输出为 FundamentalReport）
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/analysis/technical.py
**状态**: ✅ 完成
**功能**: 个股技术面分析服务，对应 quant_rules.md 第3部分，基于至少60根日线数据计算四组指标并判断共振。均线系统：四线多头/金叉/死叉（满分±3）；量价关系：7种量价模式（放量上涨/缩量上涨/放量下跌等，满分±3）；MACD：8种模式含顶/底背离检测（满分±3）；RSI/布林带：RSI位置+布林带宽（满分±3）。综合判断：满足"至少2组共振 且 总分>=5"触发买入，"至少2组共振 且 总分<=-5"触发卖出，否则观望。支撑/压力位由近20日和60日高低点均值计算。
**对外接口**: `TechnicalAnalyzer`, `TechnicalReport`, `TechnicalSignal`, `Signal`
**被谁依赖**: `backend/api/stock.py`, `backend/services/monitor/signal_detector.py`
**关键依赖**: 无内部项目依赖（内置纯 numpy 实现的 SMA/EMA/MACD/RSI/Bollinger）
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/analysis/sentiment.py
**状态**: ✅ 完成
**功能**: 市场整体情绪分析服务，对应 quant_rules.md 第4部分，以50分为基础按四个子项累加评分（总分0-100）：涨跌家数比（±20分，上涨占比>70%得+20）、涨停/跌停数量（±15分，涨停>100得+15）、北向资金净流入（±15分，含当日和5日趋势）、融资余额变化率（±10分）。总分映射到仓位建议：80+→80%仓位，60-80→60%，40-60→40%，20-40→20%，<20→空仓。`calculate_and_save_today()` 方法自动从 AKShareFeed 拉取数据并存入数据库。
**对外接口**: `MarketSentimentAnalyzer`, `SentimentScore`
**被谁依赖**: `backend/api/stock.py`, `backend/services/monitor/watcher.py`
**关键依赖**: `backend/services/data_feed/akshare_feed.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/analysis/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/backtest/engine.py
**状态**: ✅ 完成
**功能**: 日级事件驱动回测引擎，完整模拟 A 股交易规则：T+1不能当日买卖（通过 _pending_buys 集合实现）、涨跌停无法成交、手续费双边0.03%+卖出印花税0.1%、整百股建仓。核心 `run()` 方法接收历史行情字典和策略函数（回调模式），对齐多标的交易日后逐日调用策略函数获取订单并执行。计算七项标准评估指标：总收益率、年化收益率（252交易日）、最大回撤、夏普比率（无风险利率2.5%）、胜率、盈亏比。
**对外接口**: `BacktestEngine`, `BacktestResult`, `Position`
**被谁依赖**: `backend/services/backtest/evaluator.py`
**关键依赖**: 无内部项目依赖
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/backtest/evaluator.py
**状态**: ✅ 完成
**功能**: 回测结果评估器，对应 quant_rules.md 第5部分100分制评判标准，对 BacktestResult 四维度打分：年化收益（30分，>=30%满分）、最大回撤（30分，<=10%满分）、夏普比率（25分，>=2.0满分）、胜率+盈亏比组合（15分，胜率>=55%且盈亏比>=1.5满分）。总分映射等级：80+优秀/65+良好/50+及格/其余不及格，并生成针对性改进建议。
**对外接口**: `BacktestEvaluator`, `EvaluationResult`
**被谁依赖**: 无（待 API 层调用）
**关键依赖**: `backend/services/backtest/engine.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/backtest/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/monitor/signal_detector.py
**状态**: ✅ 完成
**功能**: 综合交易信号检测器，调用 TechnicalAnalyzer 对单只或批量股票分析技术指标，强制执行"至少2组指标共振"才触发信号的规则（1组共振直接过滤）。输出 TradeSignal 含置信度评级（3组及以上=高，2组=中），并从 TechnicalReport 中提取实际触发的指标细节作为 triggers 列表，供盯盘服务推送提醒使用。`batch_detect()` 支持对整个自选股列表批量检测。
**对外接口**: `SignalDetector`, `TradeSignal`
**被谁依赖**: `backend/services/monitor/watcher.py`
**关键依赖**: `backend/services/analysis/technical.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/monitor/watcher.py
**状态**: ✅ 完成
**功能**: 实时盯盘监控主服务，盘中按 settings.MONITOR_INTERVAL（默认10秒）轮询自选股行情，通过 `_is_trading_time()` 自动跳过非交易时段（周末/午休/收盘后）。每轮扫描：从 AKShareFeed 拉取近120根日线 → SignalDetector 批量检测信号 → Notifier 格式化并推送（支持控制台/钉钉 Webhook）。自选股来源支持直接 set_watchlist() 或从数据库 watchlist 表加载。Notifier 内含钉钉推送实现（httpx 异步 POST）。
**对外接口**: `MarketWatcher`, `Notifier`
**被谁依赖**: `scripts/start_monitor.bat`
**关键依赖**: `backend/core/config.py`, `backend/services/data_feed/akshare_feed.py`, `backend/services/monitor/signal_detector.py`, `backend/services/analysis/sentiment.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/monitor/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/trader/risk_control.py
**状态**: ✅ 完成
**功能**: 交易风控模块，对应 quant_rules.md 第6部分全量风控规则。`check_buy()` 执行5项买入前校验：黑名单过滤（含ST/退市/仙股<2元静态规则）、单日亏损超3%禁止继续交易、单票仓位不超25%、每日买入不超3只、单行业集中度不超40%，任一触发即拒绝。`check_stop_loss_take_profit()` 实现3种止损（固定止损7%/追踪止损高点回落10%/MA20跌破止损）+ 3档止盈（盈利15%/30%/50%分批卖出）。每日自动重置统计数据，支持动态黑名单维护。
**对外接口**: `RiskController`, `RiskCheckResult`, `RiskAction`
**被谁依赖**: 无（待交易执行层调用）
**关键依赖**: `backend/core/config.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/trader/base.py
**状态**: ✅ 完成
**功能**: 交易接口抽象基类，定义 A 股量化交易系统所有交易实现必须遵循的接口契约，包含：买入/卖出/撤单三个委托操作，查询持仓/账户资金/当日成交/当日委托四个查询操作，以及 OrderResult/Position/Balance/Trade/Order 五个标准数据结构和 OrderDirection/OrderStatus 两个枚举类型。
**对外接口**: `BaseTrader`, `OrderResult`, `Position`, `Balance`, `Trade`, `Order`, `OrderDirection`, `OrderStatus`
**被谁依赖**: `backend/services/trader/easytrader_impl.py`
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/trader/easytrader_impl.py
**状态**: ✅ 完成
**功能**: 基于 easytrader 库的实盘交易接口实现，支持华泰（ht）/银河（yh）/国金（gj）三家券商，通过配置文件登录。所有网络操作包装 `retry_on_failure` 装饰器（最多3次重试，间隔2秒）。将 easytrader 返回的原始中文字段（证券代码/股票余额/成本价/委托状态等）统一转换为 BaseTrader 标准数据结构，实现买卖/撤单/持仓/资金/成交/委托全部接口。文件开头有醒目的双语风险警告。
**对外接口**: `EasyTraderImpl`
**被谁依赖**: 无（实例化时按需创建）
**关键依赖**: `backend/services/trader/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/trader/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/stock_picker/factors.py
**状态**: ✅ 完成
**功能**: 三大类因子独立评分器，每类满分对应权重：`FundamentalFactorScorer`（满分40分，含ROE/净利润增速/营收增速/毛利率/负债率/现金流质量/PE分位7个子因子）、`TechnicalFactorScorer`（满分30分，含均线多头排列/MACD金叉/量价关系/RSI/突破形态/布林带位置6个子因子）、`SentimentFactorScorer`（满分30分，含主力资金净流入天数/北向5日持仓变化/龙虎榜机构净买入/融资买入变化/大宗交易溢价/股东户数变化6个子因子），每个子因子均有精确的档位评分规则。
**对外接口**: `FundamentalFactorScorer`, `TechnicalFactorScorer`, `SentimentFactorScorer`, `FactorScore`, `FactorGroupResult`
**被谁依赖**: `backend/services/stock_picker/scorer.py`, `backend/services/stock_picker/__init__.py`
**关键依赖**: 无内部项目依赖（接收 dict 输入）
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/stock_picker/scorer.py
**状态**: ✅ 完成
**功能**: 多因子综合评分与排名引擎，整合三大类因子评分器（基本面40+技术面30+情绪面30），对单只股票评分并按总分判定评级（强烈推荐>=80/推荐>=65/观望>=50/回避<50）。`score_batch()` 对股票列表批量评分后按总分降序排列，默认返回 TOP 20，支持自定义 top_n。`to_dataframe()` 将评分结果转为带中文列名的 DataFrame 便于展示。
**对外接口**: `ComprehensiveScorer`, `StockScoreResult`, `StockRating`
**被谁依赖**: `backend/api/picker.py`, `backend/services/stock_picker/__init__.py`
**关键依赖**: `backend/services/stock_picker/factors.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/stock_picker/screener.py
**状态**: ✅ 完成
**功能**: 股票预筛选过滤器，在多因子评分前先剔除高风险或不合格标的以减少无效计算。8条过滤规则（按优先级）：ST股、上市不足60交易日次新股、停牌中、股价<2元、商誉/净资产>50%、大股东质押>60%、连续亏损>=2年、注册制新股上市不足20天。提供 `screen()` 字典列表模式和 `screen_dataframe()` DataFrame 模式两种接口，`get_exclusion_summary()` 输出排除原因统计摘要。
**对外接口**: `StockScreener`, `ScreenResult`
**被谁依赖**: `backend/api/picker.py`, `backend/services/stock_picker/__init__.py`
**关键依赖**: 无内部项目依赖
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/stock_picker/__init__.py
**状态**: ✅ 完成
**功能**: 导出 `FundamentalFactorScorer`, `TechnicalFactorScorer`, `SentimentFactorScorer`, `ComprehensiveScorer`, `StockRating`, `StockScreener`
**对外接口**: 以上6个类
**被谁依赖**: 无（通过各自模块直接导入）
**关键依赖**: `backend/services/stock_picker/factors.py`, `backend/services/stock_picker/scorer.py`, `backend/services/stock_picker/screener.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/data_feed/base.py
**状态**: ✅ 完成
**功能**: 数据源抽象基类，定义所有数据源实现必须遵循的接口契约，包含7类数据获取方法的抽象声明：日线行情（含复权）、实时行情（支持代码列表筛选）、财务分析指标、北向资金净流入（市场维度）、北向持股（个股维度）、龙虎榜详情、融资融券明细、大宗交易、股东户数数据。
**对外接口**: `DataFeedBase`（抽象类）
**被谁依赖**: `backend/services/data_feed/akshare_feed.py`, `backend/services/data_feed/__init__.py`
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/data_feed/akshare_feed.py
**状态**: ✅ 完成
**功能**: AKShare 数据源完整实现，继承 DataFeedBase，通过东方财富 AKShare 接口提供全部数据：`get_stock_daily()` 获取前复权日 K 线、`get_stock_realtime()` 获取全 A 股实时行情（支持代码列表筛选）、`get_financial_indicator()` 获取财务分析指标、`get_north_flow()` 和 `get_north_hold_stock()` 获取北向资金（区分沪股通/深股通）、`get_dragon_tiger_list()` 获取龙虎榜详情、`get_margin_detail()` 获取融资融券明细、`get_block_trade()` 获取大宗交易、`get_shareholder_data()` 获取股东户数。所有方法均有异常处理并返回空 DataFrame。
**对外接口**: `AKShareFeed`
**被谁依赖**: `backend/api/stock.py`, `backend/services/analysis/sentiment.py`, `backend/services/monitor/watcher.py`, `backend/services/data_feed/data_updater.py`, `backend/services/data_feed/__init__.py`
**关键依赖**: `backend/services/data_feed/base.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/data_feed/data_updater.py
**状态**: 🔄 进行中
**功能**: 基于 APScheduler 的数据更新调度器，管理三类定时更新任务：盘前8:30全量更新（财务指标/股东数据等低频数据）、盘后15:30日线更新（日K线/北向资金/龙虎榜/融资融券/大宗交易）、盘中每30秒实时行情刷新并缓存。通过记录 _last_update 字典实现增量更新判断。注：当前各方法的数据库写入逻辑均标注 TODO，仅完成数据拉取部分，存储部分待实现。
**对外接口**: `DataUpdater`
**被谁依赖**: `scripts/init_data.py`, `backend/services/data_feed/__init__.py`
**关键依赖**: `backend/services/data_feed/akshare_feed.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/data_feed/__init__.py
**状态**: ✅ 完成
**功能**: 导出 `DataFeedBase`, `AKShareFeed`, `DataUpdater`
**对外接口**: 以上3个类
**被谁依赖**: 无（通过各自模块直接导入）
**关键依赖**: `backend/services/data_feed/base.py`, `backend/services/data_feed/akshare_feed.py`, `backend/services/data_feed/data_updater.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/services/__init__.py
**状态**: ✅ 完成
**功能**: 内部使用，无导出
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/tasks/jobs.py
**状态**: 🔄 进行中
**功能**: 量化交易系统全部定时作业的业务逻辑定义，包含4类异步作业函数：`job_pre_market_data_update()` 盘前8:30更新财务/北向/融资数据并运行选股、`job_intraday_signal_scan()` 盘中30秒轮询信号检测和强信号告警、`job_post_market_collection()` 盘后15:30采集全A日K线并检查止盈止损、`job_post_market_dragon_tiger()`/`job_post_market_block_trade()` 采集龙虎榜和大宗交易、`job_weekly_full_update()` 周末全量刷新。含2025/2026年法定节假日表。注：所有具体业务调用均为 TODO，框架结构完整但实现待接入。
**对外接口**: `job_pre_market_data_update`, `job_intraday_signal_scan`, `job_post_market_collection`, `job_post_market_dragon_tiger`, `job_post_market_block_trade`, `job_weekly_full_update`, `is_trading_day`, `is_trading_hours`
**被谁依赖**: `backend/tasks/__init__.py`
**关键依赖**: 无内部项目依赖（业务调用待实现）
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/tasks/scheduler.py
**状态**: ✅ 完成
**功能**: APScheduler 异步调度器配置模块，创建全局 `AsyncIOScheduler` 单例，配置内存作业存储（可选 SQLAlchemy 持久化，读取 SCHEDULER_DB_URL 环境变量），线程池（10工作线程，适合 I/O 密集）和进程池（3工作进程，适合 CPU 密集），作业默认合并错过触发且最大单实例并发数为1。提供 `start_scheduler()` 和 `shutdown_scheduler()` 两个生命周期管理函数。
**对外接口**: `scheduler`, `start_scheduler()`, `shutdown_scheduler()`, `TIMEZONE`
**被谁依赖**: `backend/tasks/__init__.py`
**关键依赖**: 无内部项目依赖
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/tasks/__init__.py
**状态**: ✅ 完成
**功能**: 任务模块统一入口，提供 `register_all_jobs()` 函数一次性注册全部定时作业到调度器（盘前8:30/盘中30秒上下午两段/盘后15:30三个子任务/周六10:00全量更新），导出调度器生命周期函数和全部作业函数、辅助函数，供 FastAPI lifespan 使用。
**对外接口**: `register_all_jobs`, `scheduler`, `start_scheduler`, `shutdown_scheduler`, 所有 job_* 函数
**被谁依赖**: 无（计划在 backend/main.py 的 lifespan 中调用，当前为 TODO）
**关键依赖**: `backend/tasks/jobs.py`, `backend/tasks/scheduler.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## backend/utils/__init__.py
**状态**: 📋 待开发
**功能**: 工具函数包，当前为空文件，计划存放通用工具函数（如日期处理、技术指标辅助计算、数据格式转换等）。
**对外接口**: 内部使用，无导出
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/main.js
**状态**: ✅ 完成
**功能**: Vue 3 应用入口，创建 Vue 应用实例并挂载三个插件：Pinia 状态管理、Vue Router 路由、Ant Design Vue 组件库（含全局 CSS reset），最终挂载到 #app DOM 节点。
**对外接口**: 内部使用
**被谁依赖**: 无（Vite 构建入口）
**关键依赖**: `frontend/src/App.vue`, `frontend/src/router/index.js`
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/App.vue
**状态**: ✅ 完成
**功能**: 应用根组件，使用 Ant Design Vue 的 Layout 组件实现左侧导航+主内容区布局，侧边栏包含大盘概览/智能选股/个股分析/策略回测/盯盘监控五个菜单项（图标+router-link），顶部 Header 常驻风险提示标语，内容区渲染 router-view。全局配置中文 locale（zhCN）。
**对外接口**: 内部使用
**被谁依赖**: `frontend/src/main.js`
**关键依赖**: `frontend/src/router/index.js`
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/router/index.js
**状态**: ✅ 完成
**功能**: Vue Router 路由配置，注册五个页面的懒加载路由：大盘概览（/）、智能选股（/picker）、个股分析（/analysis）、策略回测（/backtest）、盯盘监控（/monitor），全部采用 import() 动态导入实现路由级代码分割。
**对外接口**: 默认导出 router 实例
**被谁依赖**: `frontend/src/main.js`, `frontend/src/App.vue`
**关键依赖**: `frontend/src/views/Dashboard.vue`, `frontend/src/views/Picker.vue`, `frontend/src/views/Analysis.vue`, `frontend/src/views/Backtest.vue`, `frontend/src/views/Monitor.vue`
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/api/index.js
**状态**: ✅ 完成
**功能**: axios 实例封装，配置30秒超时，添加统一响应拦截器（失败时 console.error 并 reject），通过 Vite proxy 将 /api 前缀请求转发到 localhost:8000，无需前端硬编码后端地址。
**对外接口**: `api`（axios 实例）
**被谁依赖**: `frontend/src/views/Dashboard.vue`, `frontend/src/views/Picker.vue`, `frontend/src/views/Analysis.vue`
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/views/Dashboard.vue
**状态**: ✅ 完成
**功能**: 大盘概览页面，展示当日市场情绪仪表盘：顶部统计卡片显示情绪评分和建议仓位，中部左侧进度条展示100分制情绪评分（颜色随分值变化绿/橙/红）和四个子项得分（涨跌家数/涨停情绪/北向资金/融资余额），右侧操作提示卡片显示市场状态描述和仓位建议。页面挂载时调用 `/api/v1/stock/sentiment/today` 获取数据。
**对外接口**: 内部使用
**被谁依赖**: `frontend/src/router/index.js`
**关键依赖**: `frontend/src/api/index.js`
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/views/Picker.vue
**状态**: ✅ 完成
**功能**: 智能选股页面，用户可选择 Top 10/20/50 后点击开始选股按钮，调用 `/api/v1/picker/screen` 接口，结果以表格形式展示（排名/代码/名称/行业/综合评分进度条/基本面/技术面/情绪面分数/评级标签/详情操作），点击详情跳转到个股分析页（携带 code 参数）。评级用不同颜色标签区分（强烈推荐=红/推荐=橙/观望=蓝/回避=灰）。
**对外接口**: 内部使用
**被谁依赖**: `frontend/src/router/index.js`
**关键依赖**: `frontend/src/api/index.js`
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/views/Analysis.vue
**状态**: ✅ 完成
**功能**: 个股分析页面，提供股票代码搜索框（支持从选股页跳转时自动填充并触发分析），并发调用基本面（/fundamental）和技术面（/technical）两个接口，左侧卡片展示基本面体检结果（9项指标的安全/警告/危险标签+详细说明，以及是否允许买入的综合结论），右侧卡片展示技术面信号（买入/卖出/观望状态+总评分+共振组数+各指标子项得分+支撑压力位）。
**对外接口**: 内部使用
**被谁依赖**: `frontend/src/router/index.js`
**关键依赖**: `frontend/src/api/index.js`
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/views/Backtest.vue
**状态**: 🔄 进行中
**功能**: 策略回测页面，当前为占位页，展示空状态提示"回测功能开发中"，提供跳转到 API 文档（localhost:8000/docs）的按钮。后端回测引擎（engine.py 和 evaluator.py）已完成，需要开发此页面的参数配置表单和结果可视化（净值曲线/交易记录/评估报告）。
**对外接口**: 内部使用
**被谁依赖**: `frontend/src/router/index.js`
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/src/views/Monitor.vue
**状态**: 🔄 进行中
**功能**: 盯盘监控页面，支持手动添加/移除自选股代码标签（纯前端状态，暂未对接数据库），信号记录区展示买卖信号列表（信号方向/代码/现价/置信度/触发条件），当前信号数据来源为静态状态未对接后端 WebSocket 或轮询。顶部有风险提示 Alert。待实现：与数据库 watchlist 表的 CRUD 同步，以及信号的实时推送/轮询接入。
**对外接口**: 内部使用
**被谁依赖**: `frontend/src/router/index.js`
**关键依赖**: 无（待对接 api）
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/vite.config.js
**状态**: ✅ 完成
**功能**: Vite 构建配置，注册 @vitejs/plugin-vue 插件，配置 @ 别名指向 src 目录，开发服务器监听 5173 端口，配置 /api 路径代理到 http://localhost:8000（changeOrigin 模式，解决前后端跨域问题）。
**对外接口**: 内部使用
**被谁依赖**: 无（Vite 构建工具直接读取）
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## frontend/package.json
**状态**: ✅ 完成
**功能**: 前端项目依赖清单，生产依赖：Vue 3.4、Vue Router 4.3、Pinia 2.1（状态管理）、axios 1.6（HTTP 客户端）、ECharts 5.4+vue-echarts 6.6（图表）、Ant Design Vue 4.1+icons 7.0（UI 组件库）；开发依赖：Vite 5.0+@vitejs/plugin-vue 5.0。
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## scripts/init_data.py
**状态**: ✅ 完成
**功能**: 首次部署时执行的数据初始化脚本，提供四个独立操作：`init_database()` 建表、`fetch_stock_list()` 拉取全市场股票列表、`fetch_daily_history(days)` 拉取近 N 天历史行情、`full_init()` 按顺序执行全部步骤。支持命令行参数（--db/--stocks/--history/--all）按需单步执行。
**对外接口**: 命令行脚本，支持 --db, --stocks, --history N, --all 参数
**被谁依赖**: 无（手动执行）
**关键依赖**: `backend/core/database.py`, `backend/services/data_feed/data_updater.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## scripts/start_backend.bat
**状态**: ✅ 完成
**功能**: Windows 一键启动脚本，自动检测并创建 Python 虚拟环境，静默安装 requirements.txt 依赖，调用 init_db() 初始化数据库，然后以 --reload 模式启动 uvicorn 服务（0.0.0.0:8000），并提示 API 文档地址。
**对外接口**: 命令行脚本
**被谁依赖**: 无（手动执行）
**关键依赖**: `backend/main.py`, `backend/core/database.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## scripts/start_backend.sh
**状态**: ✅ 完成
**功能**: Linux/Mac 一键启动脚本，功能与 start_backend.bat 完全对等，兼容 bash 和 zsh 两种 activate 路径（通过 2>/dev/null 降级处理），set -e 保证出错立即退出。
**对外接口**: 命令行脚本
**被谁依赖**: 无（手动执行）
**关键依赖**: `backend/main.py`, `backend/core/database.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## scripts/start_monitor.bat
**状态**: ✅ 完成
**功能**: Windows 盯盘监控服务独立启动脚本，激活虚拟环境后以 inline Python 代码创建 MarketWatcher 实例，从数据库加载自选股并启动阻塞式轮询循环，顶部有风险提示。
**对外接口**: 命令行脚本
**被谁依赖**: 无（手动执行）
**关键依赖**: `backend/services/monitor/watcher.py`
**最后更新**: 2026-06-29 · 初始化扫描

---

## .claude/coding-standards.md
**状态**: ✅ 完成
**功能**: 项目编码规范文档，供 AI 编程助手和开发者参考，规定代码风格、注释规范、错误处理、日志输出等约定。
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## .claude/patterns/PATTERNS.md
**状态**: ✅ 完成
**功能**: 项目通用设计模式和最佳实践记录文档，供开发参考。
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描

---

## .claude/pm-config.json
**状态**: ✅ 完成
**功能**: PM Agent 配置文件，定义项目管理助手的工作参数和任务分发规则。
**对外接口**: 内部使用
**被谁依赖**: 无
**关键依赖**: 无
**最后更新**: 2026-06-29 · 初始化扫描
