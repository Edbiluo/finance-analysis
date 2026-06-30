#!/bin/bash
# 一键启动后端服务
set -e

echo "=== A股量化系统 - 后端启动 ==="

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "[1/3] 创建Python虚拟环境..."
    python -m venv venv
fi

# 激活并安装依赖
source venv/bin/activate 2>/dev/null || . venv/Scripts/activate
echo "[2/3] 安装依赖..."
pip install -r requirements.txt -q

# 初始化数据库
echo "[3/3] 初始化数据库..."
python -c "from backend.core.database import init_db; init_db(); print('数据库初始化完成')"

echo ""
echo "=== 启动 FastAPI 服务 ==="
echo "API文档: http://localhost:8000/docs"
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
