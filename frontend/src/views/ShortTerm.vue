<template>
  <div class="short-term">
    <!-- 搜索栏 -->
    <section class="search-section card">
      <div class="search-bar">
        <a-input-search
          v-model:value="keyword"
          placeholder="输入股票名称或代码，如：恒生电子 / 600570"
          enter-button="搜索"
          size="large"
          @search="onSearch"
          :loading="searching"
        />
      </div>
      <div v-if="searchResults.length" class="search-results">
        <a-tag
          v-for="s in searchResults" :key="s.code"
          class="stock-tag"
          :color="s.change_pct > 0 ? 'red' : s.change_pct < 0 ? 'green' : 'default'"
          @click="selectStock(s)"
        >
          {{ s.name }} ({{ s.code }}) {{ s.price }}
          <span :class="s.change_pct > 0 ? 'up' : 'down'">{{ s.change_pct > 0 ? '+' : '' }}{{ s.change_pct?.toFixed(2) }}%</span>
        </a-tag>
      </div>
    </section>

    <!-- 选中股票 + 推荐策略 -->
    <section v-if="selectedStock" class="recommend-section card">
      <div class="section-header">
        <h3>
          <ThunderboltOutlined /> {{ selectedStock.name }}（{{ selectedStock.code }}）策略推荐
        </h3>
        <a-tag :color="selectedStock.change_pct > 0 ? 'red' : 'green'">
          ¥{{ selectedStock.price }} {{ selectedStock.change_pct > 0 ? '+' : '' }}{{ selectedStock.change_pct?.toFixed(2) }}%
        </a-tag>
      </div>

      <a-spin :spinning="recommending">
        <div v-if="recommendations.length" class="recommend-list">
          <div
            v-for="(rec, idx) in recommendations" :key="rec.strategy_key"
            class="recommend-card"
            :class="{ selected: selectedStrategy === rec.strategy_key }"
            @click="selectedStrategy = rec.strategy_key"
          >
            <div class="rec-rank">#{{ idx + 1 }}</div>
            <div class="rec-info">
              <div class="rec-name">{{ rec.strategy_name }}</div>
              <div class="rec-reason">{{ rec.reason }}</div>
            </div>
            <div class="rec-score">
              <a-progress
                type="circle" :size="48"
                :percent="rec.score"
                :stroke-color="rec.score >= 70 ? '#52c41a' : rec.score >= 50 ? '#faad14' : '#ff4d4f'"
              />
            </div>
          </div>
        </div>
      </a-spin>

      <!-- 操作按钮 -->
      <div class="action-buttons">
        <a-button type="primary" size="large" @click="runBacktest" :loading="backtesting"
                  :disabled="!selectedStrategy">
          <LineChartOutlined /> 回测最近1月
        </a-button>
        <a-button size="large" @click="startMonitor" :loading="checkingSignal"
                  :disabled="!selectedStrategy || monitoring"
                  :type="monitoring ? 'default' : 'dashed'">
          <BellOutlined /> {{ monitoring ? '盯盘中...' : '开始盯盘' }}
        </a-button>
        <a-button v-if="monitoring" size="large" danger @click="stopMonitor">
          停止盯盘
        </a-button>
      </div>
    </section>

    <!-- 回测结果 -->
    <section v-if="backtestResult" class="backtest-section card">
      <h3><LineChartOutlined /> 回测结果 · {{ backtestResult.strategy_name }}</h3>

      <!-- 三维度评分 -->
      <div class="score-panel">
        <div class="score-item">
          <div class="score-label">交易频率</div>
          <a-progress
            :percent="backtestResult.frequency_score"
            :stroke-color="scoreColor(backtestResult.frequency_score)"
            :format="() => backtestResult.frequency_score.toFixed(0)"
          />
          <div class="score-detail">月{{ backtestResult.monthly_expected_trades }}笔</div>
        </div>
        <div class="score-item">
          <div class="score-label">交易胜率</div>
          <a-progress
            :percent="backtestResult.winrate_score"
            :stroke-color="scoreColor(backtestResult.winrate_score)"
            :format="() => backtestResult.winrate_score.toFixed(0)"
          />
          <div class="score-detail">{{ backtestResult.win_rate }}%</div>
        </div>
        <div class="score-item">
          <div class="score-label">盈亏比</div>
          <a-progress
            :percent="backtestResult.plratio_score"
            :stroke-color="scoreColor(backtestResult.plratio_score)"
            :format="() => backtestResult.plratio_score.toFixed(0)"
          />
          <div class="score-detail">{{ backtestResult.profit_loss_ratio }}</div>
        </div>
        <div class="score-overall">
          <a-progress
            type="circle" :size="80"
            :percent="backtestResult.overall_score"
            :stroke-color="scoreColor(backtestResult.overall_score)"
          >
            <template #format>
              <span class="overall-num">{{ backtestResult.overall_score.toFixed(0) }}</span>
            </template>
          </a-progress>
          <div class="overall-label">综合评分</div>
        </div>
      </div>

      <!-- 核心指标卡片 -->
      <div class="metrics-grid">
        <div class="metric" :class="backtestResult.total_return >= 0 ? 'positive' : 'negative'">
          <div class="metric-value">{{ backtestResult.total_return }}%</div>
          <div class="metric-label">总收益率</div>
        </div>
        <div class="metric">
          <div class="metric-value">{{ backtestResult.trade_count }}</div>
          <div class="metric-label">交易笔数</div>
        </div>
        <div class="metric">
          <div class="metric-value">{{ backtestResult.max_drawdown }}%</div>
          <div class="metric-label">最大回撤</div>
        </div>
        <div class="metric">
          <div class="metric-value">{{ backtestResult.sharpe_ratio }}</div>
          <div class="metric-label">夏普比率</div>
        </div>
        <div class="metric">
          <div class="metric-value">{{ backtestResult.avg_holding_days }}天</div>
          <div class="metric-label">平均持有</div>
        </div>
        <div class="metric" :class="backtestResult.expected_value >= 0 ? 'positive' : 'negative'">
          <div class="metric-value">{{ backtestResult.expected_value }}%</div>
          <div class="metric-label">每笔期望</div>
        </div>
      </div>

      <!-- 策略评价 -->
      <div class="evaluation">
        <pre>{{ backtestResult.evaluation }}</pre>
      </div>

      <!-- 净值曲线 -->
      <div class="chart-container" ref="chartRef"></div>

      <!-- 交易记录表 -->
      <a-table
        :columns="tradeColumns"
        :data-source="backtestResult.trades"
        :pagination="{ pageSize: 10 }"
        size="small"
        :scroll="{ x: 800 }"
      >
        <template #bodyCell="{ column, record }">
          <template v-if="column.key === 'direction'">
            <a-tag :color="record.direction === 'buy' ? 'red' : 'green'">
              {{ record.direction === 'buy' ? '买入' : '卖出' }}
            </a-tag>
          </template>
          <template v-if="column.key === 'profit_pct'">
            <span :class="record.profit_pct > 0 ? 'up' : record.profit_pct < 0 ? 'down' : ''">
              {{ record.profit_pct > 0 ? '+' : '' }}{{ record.profit_pct }}%
            </span>
          </template>
        </template>
      </a-table>
    </section>

    <!-- 盯盘面板 -->
    <section v-if="monitoring || actionLog.length" class="signal-section card">
      <div class="section-header">
        <h3><BellOutlined /> 自动盯盘</h3>
        <span v-if="monitoring" class="monitor-status">
          🟢 运行中 · 每{{ monitorInterval }}秒扫描 · 已扫描{{ scanCount }}次
        </span>
        <span v-else class="monitor-status off">⚪ 已停止</span>
      </div>

      <div class="monitor-info">
        <p>盯盘模式：系统自动检测信号并执行买卖，无需手动操作。</p>
        <ul>
          <li>每笔仓位：10%（约1万元）</li>
          <li>止盈/止损：策略自动控制</li>
          <li>T+1规则：买入次日才可卖出</li>
          <li>关闭盯盘后持仓保留，下次开启继续</li>
        </ul>
      </div>

      <!-- 操作日志 -->
      <div v-if="actionLog.length" class="action-log">
        <h4>交易操作日志</h4>
        <div v-for="(log, idx) in actionLog" :key="idx" class="log-item" :class="log.action">
          <span class="log-time">{{ log.time }}</span>
          <a-tag :color="log.action === 'buy' ? 'red' : 'green'" size="small">
            {{ log.action === 'buy' ? '买入' : '卖出' }}
          </a-tag>
          <span class="log-stock">{{ log.stock_name }}({{ log.stock_code }})</span>
          <span class="log-detail">
            {{ log.quantity }}股 @ ¥{{ log.price }}
            <span v-if="log.action === 'sell'" :class="log.profit >= 0 ? 'up' : 'down'">
              {{ log.profit >= 0 ? '+' : '' }}{{ log.profit }}元({{ log.profit_pct }}%)
            </span>
          </span>
          <span class="log-reason">{{ log.reason }}</span>
        </div>
      </div>

      <div v-if="monitoring && !actionLog.length" class="no-action">
        <a-empty description="暂无交易操作，系统正在监控中..." :image-style="{ height: '40px' }" />
      </div>
    </section>

    <!-- 模拟账户 -->
    <section class="account-section card">
      <div class="section-header">
        <h3><DollarOutlined /> 模拟账户</h3>
        <a-button size="small" danger @click="resetAccount">重置</a-button>
      </div>
      <a-spin :spinning="loadingAccount">
        <div v-if="account" class="account-overview">
          <div class="account-stat">
            <div class="stat-value">¥{{ account.total_assets?.toLocaleString() }}</div>
            <div class="stat-label">总资产</div>
          </div>
          <div class="account-stat">
            <div class="stat-value">¥{{ account.cash?.toLocaleString() }}</div>
            <div class="stat-label">可用现金</div>
          </div>
          <div class="account-stat" :class="account.total_profit >= 0 ? 'positive' : 'negative'">
            <div class="stat-value">{{ account.total_profit_pct >= 0 ? '+' : '' }}{{ account.total_profit_pct }}%</div>
            <div class="stat-label">累计收益</div>
          </div>
          <div class="account-stat">
            <div class="stat-value">{{ account.win_rate }}%</div>
            <div class="stat-label">胜率</div>
          </div>
          <div class="account-stat">
            <div class="stat-value">{{ account.position_count }}/{{ account.position_count + account.available_slots }}</div>
            <div class="stat-label">持仓/上限</div>
          </div>
        </div>

        <!-- 当前持仓 -->
        <div v-if="account?.positions?.length" class="positions">
          <h4>当前持仓</h4>
          <a-table
            :columns="positionColumns"
            :data-source="account.positions"
            :pagination="false"
            size="small"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'profit_pct'">
                <span :class="record.profit_pct > 0 ? 'up' : 'down'">
                  {{ record.profit_pct > 0 ? '+' : '' }}{{ record.profit_pct }}%
                </span>
              </template>
            </template>
          </a-table>
        </div>
      </a-spin>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { message } from 'ant-design-vue'
import {
  ThunderboltOutlined, LineChartOutlined, BellOutlined, DollarOutlined,
} from '@ant-design/icons-vue'
import * as echarts from 'echarts'
import { api } from '../api'

// ====== 状态 ======
const keyword = ref('')
const searching = ref(false)
const searchResults = ref([])
const selectedStock = ref(null)
const recommending = ref(false)
const recommendations = ref([])
const selectedStrategy = ref('')
const backtesting = ref(false)
const backtestResult = ref(null)
const checkingSignal = ref(false)
const executing = ref(false)
const account = ref(null)
const loadingAccount = ref(false)
const chartRef = ref(null)

// 盯盘状态
const monitoring = ref(false)
const monitorInterval = ref(10) // 秒
const scanCount = ref(0)
const actionLog = ref([])  // 交易操作日志
let monitorTimer = null

// 表格列
const tradeColumns = [
  { title: '时间', dataIndex: 'trade_time', key: 'trade_time', width: 160 },
  { title: '方向', dataIndex: 'direction', key: 'direction', width: 70 },
  { title: '价格', dataIndex: 'price', key: 'price', width: 80 },
  { title: '数量', dataIndex: 'quantity', key: 'quantity', width: 80 },
  { title: '金额', dataIndex: 'amount', key: 'amount', width: 100 },
  { title: '盈亏%', dataIndex: 'profit_pct', key: 'profit_pct', width: 80 },
  { title: '原因', dataIndex: 'signal_reason', key: 'signal_reason', ellipsis: true },
]

const positionColumns = [
  { title: '股票', dataIndex: 'stock_name', key: 'stock_name', width: 100 },
  { title: '代码', dataIndex: 'stock_code', key: 'stock_code', width: 80 },
  { title: '数量', dataIndex: 'quantity', key: 'quantity', width: 70 },
  { title: '成本', dataIndex: 'avg_cost', key: 'avg_cost', width: 80 },
  { title: '现价', dataIndex: 'current_price', key: 'current_price', width: 80 },
  { title: '盈亏%', dataIndex: 'profit_pct', key: 'profit_pct', width: 80 },
  { title: '策略', dataIndex: 'strategy_name', key: 'strategy_name', width: 100 },
  { title: '持有天数', dataIndex: 'holding_days', key: 'holding_days', width: 80 },
]

// ====== 方法 ======

async function onSearch() {
  if (!keyword.value.trim()) return
  searching.value = true
  try {
    const { data } = await api.get(`/api/short-term/stock/search/${keyword.value.trim()}`)
    searchResults.value = data.results || []
    if (!searchResults.value.length) {
      message.warning('未找到匹配的股票')
    }
  } catch (e) {
    message.error('搜索失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    searching.value = false
  }
}

async function selectStock(stock) {
  selectedStock.value = stock
  searchResults.value = []
  backtestResult.value = null
  actionLog.value = []
  selectedStrategy.value = ''
  stopMonitor()  // 切换股票时停止旧的盯盘
  // 获取策略推荐
  recommending.value = true
  try {
    const { data } = await api.get(`/api/short-term/recommend/${stock.code}`, {
      params: { stock_name: stock.name }
    })
    recommendations.value = data.recommendations || []
    if (recommendations.value.length) {
      selectedStrategy.value = recommendations.value[0].strategy_key
    }
  } catch (e) {
    message.error('获取推荐失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    recommending.value = false
  }
}

async function runBacktest() {
  if (!selectedStock.value || !selectedStrategy.value) return
  backtesting.value = true
  backtestResult.value = null
  try {
    const { data } = await api.post('/api/short-term/backtest', {
      stock_code: selectedStock.value.code,
      stock_name: selectedStock.value.name,
      strategy_key: selectedStrategy.value,
      days: 30,
      initial_capital: 100000,
    })
    if (data.success) {
      backtestResult.value = data.result
      await nextTick()
      renderChart()
    }
  } catch (e) {
    message.error('回测失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    backtesting.value = false
  }
}

// ====== 盯盘逻辑（全自动） ======

function startMonitor() {
  if (monitoring.value || !selectedStock.value) return
  monitoring.value = true
  scanCount.value = 0
  message.success(`开始自动盯盘 ${selectedStock.value.name}，系统将自动买卖`)
  // 立即扫描一次
  doScan()
  // 定时扫描
  monitorTimer = setInterval(doScan, monitorInterval.value * 1000)
}

function stopMonitor() {
  monitoring.value = false
  if (monitorTimer) {
    clearInterval(monitorTimer)
    monitorTimer = null
  }
  if (scanCount.value > 0) {
    message.info('盯盘已停止，持仓保留')
  }
}

async function doScan() {
  if (!selectedStock.value || !selectedStrategy.value) return
  try {
    const { data } = await api.post('/api/short-term/monitor/scan', {
      stock_codes: [selectedStock.value.code],
      strategy_key: selectedStrategy.value,
    })
    scanCount.value++

    // 更新账户状态
    if (data.account) {
      account.value = data.account
    }

    // 记录操作日志
    if (data.actions && data.actions.length > 0) {
      for (const action of data.actions) {
        actionLog.value.unshift({
          time: data.scan_time,
          ...action,
        })
      }
      // 只保留最近30条
      if (actionLog.value.length > 30) {
        actionLog.value = actionLog.value.slice(0, 30)
      }
      // 提醒
      for (const action of data.actions) {
        if (action.action === 'buy') {
          message.success(`🟢 自动买入 ${action.stock_name} ${action.quantity}股 @¥${action.price}`)
        } else {
          const emoji = action.profit >= 0 ? '🟢' : '🔴'
          message.info(`${emoji} 自动卖出 ${action.stock_name} ${action.profit >= 0 ? '+' : ''}${action.profit}元`)
        }
      }
    }
  } catch (e) {
    console.error('扫描失败:', e)
  }
}

// ====== 账户 ======

async function loadAccount() {
  loadingAccount.value = true
  try {
    const { data } = await api.get('/api/short-term/account')
    account.value = data
  } catch (e) {
    console.error('加载账户失败:', e)
  } finally {
    loadingAccount.value = false
  }
}

async function resetAccount() {
  try {
    await api.post('/api/short-term/account/reset')
    message.success('账户已重置')
    await loadAccount()
  } catch (e) {
    message.error('重置失败')
  }
}

// ====== 图表 ======

function renderChart() {
  if (!chartRef.value || !backtestResult.value?.equity_curve?.length) return
  const chart = echarts.init(chartRef.value)
  const curve = backtestResult.value.equity_curve

  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['净值(万)', '收益率%'] },
    grid: { left: 60, right: 60, top: 40, bottom: 30 },
    xAxis: {
      type: 'category',
      data: curve.map(d => d.date),
      axisLabel: { fontSize: 10 },
    },
    yAxis: [
      { type: 'value', name: '净值(万)', axisLabel: { formatter: v => (v/10000).toFixed(1) } },
      { type: 'value', name: '收益%', position: 'right' },
    ],
    series: [
      {
        name: '净值(万)',
        type: 'line',
        data: curve.map(d => d.total_assets),
        smooth: true,
        lineStyle: { width: 2 },
        areaStyle: { opacity: 0.1 },
      },
      {
        name: '收益率%',
        type: 'line',
        yAxisIndex: 1,
        data: curve.map(d => d.return_pct?.toFixed(2)),
        smooth: true,
        lineStyle: { width: 1.5, type: 'dashed' },
      },
    ],
  })
}

function scoreColor(score) {
  if (score >= 70) return '#52c41a'
  if (score >= 50) return '#faad14'
  return '#ff4d4f'
}

// ====== 生命周期 ======
onMounted(() => {
  loadAccount()
})

onUnmounted(() => {
  stopMonitor()  // 离开页面时停止盯盘
})
</script>

<style scoped>
.short-term {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card {
  background: #fff;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 3px rgba(0,0,0,.06);
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}
.section-header h3 { margin: 0; font-size: 15px; }

/* 搜索 */
.search-bar { max-width: 600px; }
.search-results { margin-top: 12px; display: flex; flex-wrap: wrap; gap: 8px; }
.stock-tag { cursor: pointer; font-size: 13px; padding: 4px 10px; }

/* 推荐 */
.recommend-list { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
.recommend-card {
  flex: 1;
  min-width: 200px;
  border: 2px solid #f0f0f0;
  border-radius: 8px;
  padding: 14px;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  transition: all .2s;
}
.recommend-card:hover { border-color: #1890ff; }
.recommend-card.selected { border-color: #1890ff; background: #f0f8ff; }
.rec-rank { font-size: 20px; font-weight: 700; color: #999; }
.rec-info { flex: 1; }
.rec-name { font-weight: 600; font-size: 14px; margin-bottom: 4px; }
.rec-reason { font-size: 12px; color: #666; }

/* 按钮 */
.action-buttons { display: flex; gap: 12px; margin-top: 16px; }

/* 评分面板 */
.score-panel {
  display: flex; align-items: center; gap: 24px;
  padding: 16px; background: #fafafa; border-radius: 8px; margin-bottom: 16px;
}
.score-item { flex: 1; }
.score-label { font-size: 12px; color: #666; margin-bottom: 6px; }
.score-detail { font-size: 11px; color: #999; margin-top: 2px; }
.score-overall { text-align: center; }
.overall-num { font-size: 18px; font-weight: 700; }
.overall-label { font-size: 11px; color: #666; margin-top: 4px; }

/* 指标网格 */
.metrics-grid {
  display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 16px;
}
.metric {
  text-align: center; padding: 12px 8px;
  background: #fafafa; border-radius: 6px;
}
.metric-value { font-size: 16px; font-weight: 700; }
.metric-label { font-size: 11px; color: #666; margin-top: 4px; }
.metric.positive .metric-value { color: #cf1322; }
.metric.negative .metric-value { color: #3f8600; }

/* 评价 */
.evaluation {
  background: #f6f8fa; border-radius: 6px; padding: 12px 16px; margin-bottom: 16px;
  font-size: 13px; line-height: 1.6; white-space: pre-wrap;
}
.evaluation pre { margin: 0; font-family: inherit; }

/* 图表 */
.chart-container { width: 100%; height: 300px; margin-bottom: 16px; }

/* 盯盘面板 */
.monitor-status { font-size: 12px; color: #52c41a; }
.monitor-status.off { color: #999; }
.monitor-info { font-size: 13px; color: #666; margin-bottom: 16px; }
.monitor-info ul { margin: 8px 0 0 20px; padding: 0; }
.monitor-info li { margin: 4px 0; }
.no-action { padding: 20px 0; }

/* 操作日志 */
.action-log { margin-top: 16px; }
.action-log h4 { font-size: 13px; color: #333; margin-bottom: 8px; }
.log-item { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border-radius: 6px; margin-bottom: 4px; font-size: 12px; }
.log-item.buy { background: #fff1f0; }
.log-item.sell { background: #f6ffed; }
.log-time { color: #999; min-width: 65px; }
.log-stock { font-weight: 600; min-width: 100px; }
.log-detail { min-width: 160px; }
.log-reason { color: #666; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* 账户 */
.account-overview {
  display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 16px;
}
.account-stat {
  flex: 1; min-width: 100px; text-align: center;
  padding: 12px; background: #fafafa; border-radius: 6px;
}
.stat-value { font-size: 16px; font-weight: 700; }
.stat-label { font-size: 11px; color: #666; margin-top: 4px; }
.account-stat.positive .stat-value { color: #cf1322; }
.account-stat.negative .stat-value { color: #3f8600; }

.positions h4 { font-size: 13px; margin-bottom: 8px; }

/* 颜色 */
.up { color: #cf1322; }
.down { color: #3f8600; }
</style>
