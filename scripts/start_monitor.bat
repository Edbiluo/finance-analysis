@echo off
echo === A股量化系统 - 盯盘监控服务 ===
echo ⚠️ 风险提示：本工具仅供辅助参考，不构成投资建议，请自行承担投资风险

call venv\Scripts\activate
python -c "
from backend.services.monitor.watcher import MarketWatcher
watcher = MarketWatcher()
watcher.load_watchlist_from_db()
print(f'已加载自选股，开始盯盘...')
watcher.start()
"
