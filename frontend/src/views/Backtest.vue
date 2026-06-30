<template>
  <div class="page-stack">

    <!-- 参数输入卡 -->
    <div class="card param-card">
      <h3 class="card-title">回测参数</h3>
      <div class="param-grid">
        <div class="param-field">
          <label>股票代码</label>
          <a-auto-complete
            v-model:value="form.ts_code"
            :options="searchOptions"
            :filter-option="false"
            placeholder="如 600519 / 贵州茅台"
            style="width:100%"
            @search="onSearch"
            @select="v => form.ts_code = v"
          />
        </div>
        <div class="param-field">
          <label>开始日期</label>
          <a-input v-model:value="form.start_date" placeholder="2025-07-01" />
        </div>
        <div class="param-field">
          <label>结束日期</label>
          <a-input v-model:value="form.end_date" placeholder="2026-06-29" />
        </div>
        <div class="param-field">
          <label>初始资金（元）</label>
          <a-input-number
            v-model:value="form.initial_capital"
            :min="10000" :step="10000"
            :formatter="v => `¥ ${Number(v).toLocaleString()}`"
            style="width:100%"
          />
        </div>
        <div class="param-field">
          <label>策略选择</label>
          <a-select v-model:value="form.strategy" style="width:100%">
            <a-select-option value="multi_factor">⭐ 多因子共振 + 风控 + 情绪仓位</a-select-option>
            <a-select-option value="ma_cross">MA5/MA20 均线交叉</a-select-option>
            <a-select-option value="macd">MACD 金叉死叉</a-select-option>
            <a-select-option value="rsi">RSI 超买超卖</a-select-option>
          </a-select>
        </div>
        <div class="param-field param-btn">
          <a-button type="primary" size="large" block :loading="loading" @click="runBacktest">
            ▶ 运行回测
          </a-button>
        </div>
      </div>

      <!-- 策略说明 -->
      <div class="strategy-hint">
        <span v-if="form.strategy === 'multi_factor'">
          <b>⭐ 多因子共振策略：</b>MA均线+MACD+量价+RSI 四组指标独立打分，至少2组同向且总分≥5才触发买入。
          内置三层风控：固定止损-7%、追踪止损-10%、分批止盈(+15%/+30%/+50%)。
          市场情绪驱动仓位：20日上涨比>55%才允许满仓，<40%不开新仓。
        </span>
        <span v-else-if="form.strategy === 'ma_cross'">
          <b>MA均线交叉：</b>MA5上穿MA20买入，下穿卖出。含风控规则（止损-7%/追踪止损/分批止盈）。
        </span>
        <span v-else-if="form.strategy === 'macd'">
          <b>MACD金叉死叉：</b>DIF上穿DEA买入，下穿卖出。含风控规则。
        </span>
        <span v-else>
          <b>RSI超买超卖：</b>RSI&lt;35时买入，RSI&gt;70时卖出。含风控规则。
        </span>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-if="!result && !loading" class="card empty-card">
      <div class="empty-icon">⟳</div>
      <div class="empty-title">设置参数后点击「运行回测」</div>
      <div class="empty-sub">系统将在历史数据上模拟交易，评估策略表现<br>已内置 A股 T+1、手续费 0.03%、印花税 0.1%</div>
    </div>

    <a-spin :spinning="loading">
      <div v-if="result" class="inner-stack">

        <!-- 结果标题 -->
        <div class="result-header">
          <span class="rh-name">{{ result.stock_name }}（{{ result.ts_code.split('.')[0] }}）· {{ result.strategy_name }}</span>
          <span class="rh-period">{{ result.start_date }} ~ {{ result.end_date }}</span>
        </div>

        <!-- 核心指标 -->
        <div class="metrics-grid">
          <div class="card metric-card" v-for="m in metrics" :key="m.label"
               :class="{ 'metric-good': m.good, 'metric-bad': m.bad }">
            <div class="metric-val num" :class="m.cls">{{ m.val }}</div>
            <div class="metric-label">{{ m.label }}</div>
            <div class="metric-bench" v-if="m.bench != null">基准 {{ m.bench }}</div>
          </div>
        </div>

        <!-- 净值曲线 -->
        <div class="card chart-card">
          <div class="chart-head">
            <span class="ch-title">策略净值曲线 vs 买入持有</span>
            <div class="ch-legend">
              <span><i class="ldot" style="background:var(--accent)"></i> 策略</span>
              <span><i class="ldot" style="background:var(--text-3)"></i> 买入持有</span>
            </div>
          </div>
          <div ref="chartEl" style="height:320px;width:100%" />
        </div>

        <!-- 交易明细 -->
        <div class="card trades-card">
          <div class="trades-head">
            <span class="th-title">交易记录</span>
            <span class="th-sub">共 {{ result.trades.length }} 笔，有效成交 {{ result.total_trades }} 笔</span>
          </div>
          <a-table
            :columns="tradeColumns"
            :data-source="result.trades"
            :pagination="{ pageSize: 10, size: 'small' }"
            size="small"
            row-key="date"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'action'">
                <a-tag :color="actionColor(record.action)">{{ record.action }}</a-tag>
              </template>
              <template v-if="column.key === 'pnl_pct'">
                <span v-if="record.pnl_pct != null" class="num"
                      :class="record.pnl_pct >= 0 ? 'up' : 'down'">
                  {{ record.pnl_pct >= 0 ? '+' : '' }}{{ record.pnl_pct }}%
                </span>
                <span v-else class="muted">—</span>
              </template>
            </template>
          </a-table>
        </div>

        <!-- 风控事件 -->
        <div v-if="result.risk_events && result.risk_events.length" class="card trades-card">
          <div class="trades-head">
            <span class="th-title">风控触发记录</span>
            <span class="th-sub">共 {{ result.risk_events.length }} 次触发</span>
          </div>
          <a-table
            :columns="riskColumns"
            :data-source="result.risk_events"
            :pagination="{ pageSize: 5, size: 'small' }"
            size="small"
            row-key="date"
          />
        </div>

      </div>
    </a-spin>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue'
import * as echarts from 'echarts'
import { api } from '../api'

const loading = ref(false)
const result  = ref(null)
const chartEl = ref(null)
let chartInstance = null
let allStocks = []

const form = ref({
  ts_code:        '',
  start_date:     '2025-07-01',
  end_date:       '2026-06-29',
  initial_capital: 100000,
  strategy:       'multi_factor',
})

const searchOptions = ref([])

function onSearch(val) {
  if (!val) { searchOptions.value = []; return }
  searchOptions.value = allStocks
    .filter(s => s.ts_code.split('.')[0].startsWith(val) || s.name.includes(val))
    .slice(0, 8)
    .map(s => ({ value: s.ts_code, label: `${s.ts_code.split('.')[0]}  ${s.name}` }))
}

async function runBacktest() {
  if (!form.value.ts_code) { alert('请输入股票代码'); return }
  const ts = form.value.ts_code
  const tsCode = ts.includes('.') ? ts : (ts.startsWith('6') ? `${ts}.SH` : `${ts}.SZ`)

  loading.value = true
  result.value = null
  destroyChart()

  try {
    const res = await api.post('/api/v1/backtest/run', { ...form.value, ts_code: tsCode })
    result.value = res.data
    await nextTick()
    renderChart()
  } catch (e) {
    const msg = e.response?.data?.detail || e.message
    alert('回测失败：' + msg)
  } finally {
    loading.value = false
  }
}

const metrics = computed(() => {
  if (!result.value) return []
  const r = result.value
  const benchReturn = r.equity_curve.benchmark.length > 0
    ? ((r.equity_curve.benchmark.at(-1) - r.initial_capital) / r.initial_capital * 100).toFixed(2)
    : null
  return [
    { label: '总收益率',   val: `${r.total_return}%`,   cls: r.total_return >= 0 ? 'up' : 'down', bench: benchReturn ? `${benchReturn}%` : null },
    { label: '年化收益率', val: `${r.annual_return}%`,  cls: r.annual_return >= 0 ? 'up' : 'down', bench: null },
    { label: '最大回撤',   val: `-${r.max_drawdown}%`,  cls: r.max_drawdown > 20 ? 'down' : '', bench: null },
    { label: '夏普比率',   val: r.sharpe_ratio,         cls: r.sharpe_ratio > 1 ? 'up' : '', bench: null },
    { label: '胜率',       val: `${r.win_rate}%`,       cls: r.win_rate > 50 ? 'up' : '', bench: null },
    { label: '盈亏比',     val: r.profit_loss_ratio,    cls: r.profit_loss_ratio > 1 ? 'up' : '', bench: null },
    { label: '交易次数',   val: r.total_trades,         cls: '', bench: null },
    { label: '最终资产',   val: `¥${r.final_capital.toLocaleString()}`, cls: r.final_capital >= r.initial_capital ? 'up' : 'down', bench: null },
  ]
})

const tradeColumns = [
  { title: '日期',   dataIndex: 'date',      key: 'date',      width: 110 },
  { title: '操作',   dataIndex: 'action',    key: 'action',    width: 100 },
  { title: '价格',   dataIndex: 'price',     key: 'price',     width: 80, align: 'right' },
  { title: '股数',   dataIndex: 'shares',    key: 'shares',    width: 80, align: 'right' },
  { title: '金额',   dataIndex: 'amount',    key: 'amount',    width: 110, align: 'right',
    customRender: ({ text }) => `¥${Number(text).toFixed(0)}` },
  { title: '收益率', dataIndex: 'pnl_pct',   key: 'pnl_pct',  width: 90, align: 'right' },
  { title: '持仓天数', dataIndex: 'hold_days', key: 'hold_days', width: 90, align: 'right',
    customRender: ({ text }) => text != null ? `${text}天` : '—' },
]

const riskColumns = [
  { title: '日期',   dataIndex: 'date',   key: 'date',   width: 110 },
  { title: '类型',   dataIndex: 'type',   key: 'type',   width: 140 },
  { title: '收益率', dataIndex: 'pnl',    key: 'pnl',    width: 80, align: 'right',
    customRender: ({ text }) => text != null ? `${text}%` : '—' },
  { title: '详情',   dataIndex: 'detail', key: 'detail', ellipsis: true },
]

const actionColor = (a) => {
  if (a === '买入') return 'red'
  if (a.includes('止损') || a.includes('强制')) return 'volcano'
  if (a.includes('止盈')) return 'cyan'
  return 'green'
}

function destroyChart() {
  if (chartInstance) { chartInstance.dispose(); chartInstance = null }
}

function renderChart() {
  if (!chartEl.value || !result.value?.equity_curve) return
  chartInstance = echarts.init(chartEl.value)

  const { dates, strategy, benchmark } = result.value.equity_curve
  const init = result.value.initial_capital

  // 转为净值（从1开始）
  const stratNV = strategy.map(v => +(v / init).toFixed(4))
  const benchNV = benchmark.map(v => +(v / init).toFixed(4))

  chartInstance.setOption({
    animation: false,
    backgroundColor: '#ffffff',
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        const d = params[0].name
        return params.map(p =>
          `${p.marker}${p.seriesName}: <b>${p.value}</b>`
        ).join('<br>') + `<br><span style="color:#8FA3B0">${d}</span>`
      },
      backgroundColor: '#fff',
      borderColor: '#E4EAF0',
      textStyle: { color: '#0D1B2A', fontSize: 12 },
    },
    legend: {
      data: ['策略净值', '买入持有'], top: 4, right: 12,
      textStyle: { color: '#8FA3B0', fontSize: 11 }, itemHeight: 8,
    },
    grid: { left: 56, right: 16, top: 36, bottom: 40 },
    xAxis: {
      type: 'category', data: dates,
      axisLabel: {
        color: '#8FA3B0', fontSize: 10,
        formatter: v => v.slice(0, 7),  // 只显示年月
      },
      axisLine: { lineStyle: { color: '#E4EAF0' } },
      splitLine: { show: false },
    },
    yAxis: {
      scale: true,
      axisLabel: {
        color: '#8FA3B0', fontSize: 10,
        formatter: v => v.toFixed(2),
      },
      splitLine: { lineStyle: { color: '#F0F4F8' } },
      axisLine: { show: false }, axisTick: { show: false },
    },
    dataZoom: [
      { type: 'inside', start: 0, end: 100 },
      { type: 'slider', bottom: 4, height: 18, start: 0, end: 100,
        borderColor: '#E4EAF0', fillerColor: 'rgba(21,101,192,.06)',
        handleStyle: { color: '#1565C0' }, textStyle: { color: '#8FA3B0' } },
    ],
    series: [
      {
        name: '策略净值', type: 'line', data: stratNV,
        smooth: false, lineStyle: { width: 2, color: '#1565C0' },
        showSymbol: false,
        areaStyle: { color: new echarts.graphic.LinearGradient(0,0,0,1, [
          { offset: 0, color: 'rgba(21,101,192,.15)' },
          { offset: 1, color: 'rgba(21,101,192,.02)' },
        ])},
      },
      {
        name: '买入持有', type: 'line', data: benchNV,
        smooth: false, lineStyle: { width: 1.5, type: 'dashed', color: '#90A4AE' },
        showSymbol: false,
      },
    ],
  })
}

onMounted(async () => {
  const res = await api.get('/api/v1/stock/list').catch(() => null)
  if (res) allStocks = res.data
})
onBeforeUnmount(() => destroyChart())
</script>

<style scoped>
.page-stack { display: flex; flex-direction: column; gap: var(--gap); }

/* ---- 参数卡 ---- */
.card-title { font-size: 14px; font-weight: 700; color: var(--text-1); margin: 0 0 16px; }
.param-card { padding: 20px 24px; }

.param-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px 20px;
}
.param-field { display: flex; flex-direction: column; gap: 6px; }
.param-field label { font-size: 11px; font-weight: 600; color: var(--text-3); text-transform: uppercase; letter-spacing: .4px; }
.param-btn { align-self: flex-end; }

.strategy-hint {
  margin-top: 14px;
  padding: 10px 14px;
  background: var(--muted-bg);
  border-radius: var(--r);
  font-size: 12px;
  color: var(--text-2);
  line-height: 1.6;
  border-left: 3px solid var(--accent);
}

/* ---- 空状态 ---- */
.empty-card {
  display: flex; flex-direction: column; align-items: center;
  padding: 60px 20px; text-align: center; gap: 10px;
}
.empty-icon { font-size: 40px; color: var(--text-3); }
.empty-title { font-size: 15px; font-weight: 600; color: var(--text-2); }
.empty-sub { font-size: 12px; color: var(--text-3); line-height: 1.7; }

/* ---- 结果区 ---- */
.inner-stack { display: flex; flex-direction: column; gap: var(--gap); }

.result-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 2px;
}
.rh-name   { font-size: 14px; font-weight: 700; color: var(--text-1); }
.rh-period { font-size: 12px; color: var(--text-3); }

/* ---- 指标卡 ---- */
.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--gap);
}
.metric-card {
  padding: 16px 20px;
  display: flex; flex-direction: column; gap: 6px;
}
.metric-val   { font-size: 24px; font-weight: 700; line-height: 1; }
.metric-label { font-size: 11px; color: var(--text-3); text-transform: uppercase; letter-spacing: .4px; }
.metric-bench { font-size: 11px; color: var(--text-3); }
.metric-bench::before { content: '基准 '; }

/* ---- 图表 ---- */
.chart-card { padding: 14px 16px; }
.chart-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.ch-title   { font-size: 12px; font-weight: 600; color: var(--text-2); }
.ch-legend  { display: flex; gap: 12px; font-size: 11px; color: var(--text-3); }
.ch-legend span { display: flex; align-items: center; gap: 4px; }
.ldot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; }

/* ---- 交易明细 ---- */
.trades-card { padding: 16px 20px; }
.trades-head { display: flex; align-items: baseline; gap: 10px; margin-bottom: 14px; }
.th-title { font-size: 13px; font-weight: 600; color: var(--text-1); }
.th-sub   { font-size: 11px; color: var(--text-3); }
.muted    { color: var(--text-3); }
</style>
