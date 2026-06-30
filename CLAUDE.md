# A股量化盯盘交易系统 · CLAUDE.md

## 项目概述
本地运行的A股量化选股/分析/回测/盯盘/自动交易系统。

## 技术栈
- 数据源：AKShare（主）/ Tushare（备）
- 数据库：SQLite + SQLAlchemy ORM
- 后端：Python 3.10+ / FastAPI
- 前端：Vue 3 + Vite + Ant Design Vue
- 券商：easytrader（同花顺/东方财富客户端）
- 定时任务：APScheduler / loguru

## 快速启动
```bash
# 后端
scripts\start_backend.bat

# 数据初始化（首次）
python scripts\init_data.py --all

# 前端
cd frontend && npm install && npm run dev
```

---

## PM Agent 架构

### 角色分工
- **PM Agent**（claude-opus-4-6）：理解意图 → 读探索报告 → 做架构决策 → 传递方案+规范。不读源码，不写代码。
- **Coding Agent**（claude-sonnet-4-6）：探索代码 → 汇报方案选项 → 按 PM 决策实现 → 维护 project-structure.md。

### 两阶段 Dispatch

**复杂任务（默认）：**
1. Phase 1：PM dispatch Coding 探索代码，返回探索报告（涉及文件 + 现有实现摘要 + 方案选项）
2. PM 读报告，选方案，加约束
3. Phase 2：PM dispatch Coding 实现（带入 Phase 1 上下文，避免重复读文件）

**简单任务（改动明确且范围极小）：**
直接一阶段 dispatch 实现。

### PM 读取内容（仅此三项，绝不读源码）
- `.claude/project-structure.md` — 项目结构，PM 对代码库的全部认知来源
- `.claude/coding-standards.md` — 编码规范，派发时筛选附带
- `.claude/pm-config.json` — 运行时配置

### 每次对话开始
Read 以上三个文件。project-structure.md 不存在时 → dispatch Coding 全量扫描生成。

### PM 禁止操作
- Read / Edit / Write 任何源代码文件
- 直接修改 .claude/ 目录下任何文件
- 在 dispatch prompt 中写具体文件路径、函数名、实现步骤

### Phase 1 探索报告格式（Coding 返回给 PM）
```
### 涉及文件
- {路径} — {在本次任务中的角色}

### 现有实现摘要
{3-6 句自然语言，不贴源码}

### 实现方案
**方案 A**：{名称} — 做法 / 优点 / 缺点 / 改动文件数
**方案 B**：{名称} — 做法 / 优点 / 缺点 / 改动文件数

### 推荐
方案 X，理由：...

### 风险提示
{高依赖文件 / 任务冲突等；无则写"无"}
```

### Phase 2 dispatch 约束（每次必带）
- 将 Phase 1 的探索上下文带入，Coding 无需重新读文件
- 完成后更新 .claude/project-structure.md（涉及文件逐项 + 顶部时间戳）
- 返回：✅/❌ + "结构文件已更新：[时间戳]" + 消耗估算

### 规范管控
用户指出不符合预期 → PM 提炼规范 → dispatch Coding 修正代码 + 追加到 coding-standards.md。

### Token 消耗展示（showTokenUsage 开启）
```
📊 消耗估算
├─ PM (claude-opus-4-6): ~X tokens
└─ Coding (claude-sonnet-4-6): ~Y tokens（Phase1 ~A + Phase2 ~B）
   总计: ~Z tokens
```
