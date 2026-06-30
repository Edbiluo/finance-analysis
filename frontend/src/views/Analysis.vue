<template>
  <div class="page-stack">
    <!-- 搜索栏 -->
    <div class="card search-row">
      <a-auto-complete
        v-model:value="inputCode"
        :options="searchOptions"
        :filter-option="false"
        placeholder="输入股票代码或名称，如 000001 / 贵州茅台"
        style="width:300px"
        @search="onSearch"
        @select="v => analyze(v)"
        @keydown.enter="analyze(inputCode)"
      />
      <a-button type="primary" :loading="loading" @click="analyze(inputCode)">生成研报</a-button>
      <span class="hint">支持沪深300 + 中证500 共800只</span>
    </div>

    <!-- 空状态 -->
    <div v-if="!report && !loading" class="empty-state">
      <div class="es-icon">◈</div>
      <div class="es-title">个股研报分析</div>
      <div class="es-desc">输入股票代码，AI 金融专家生成完整操作建议</div>
      <div class="es-tags">
        <span>买卖点标注</span><span>操作建议与目标价</span><span>趋势预测</span><span>最新资讯</span>
      </div>
    </div>

    <a-spin :spinning="loading">
      <div v-if="report" class="inner-stack">

        <!-- ① 股票快照 -->
        <div class="card snap-card">
          <div class="snap-main">
            <span class="snap-name">{{ report.stock.name }}</span>
            <span class="snap-code num">{{ report.stock.ts_code.split('.')[0] }}</span>
            <span class="snap-tag">{{ report.stock.industry }}</span>
          </div>
          <div class="snap-price-group">
            <span class="snap-price num" :class="pctClass(report.stock.pct_chg)">{{ report.stock.close }}</span>
            <span class="snap-pct num" :class="pctClass(report.stock.pct_chg)">{{ fmtPct(report.stock.pct_chg) }}</span>
          </div>
          <div class="snap-meta">
            <div v-for="m in snapMeta" :key="m.l" class="sm">
              <span class="sm-l">{{ m.l }}</span>
              <span class="sm-v num" :class="m.c">{{ m.v }}</span>
            </div>
          </div>
        </div>

        <!-- ② 操作建议（核心） -->
        <div v-if="hasRec" class="card advice-card" :class="adviceColorClass">
          <div class="advice-head">
            <span class="action-badge" :class="adviceColorClass">{{ rec.action }}</span>
            <span class="conf-tag">{{ rec.confidence }}置信</span>
            <span class="rr-tag" v-if="rec.risk_reward > 0">盈亏比 {{ rec.risk_reward }}x</span>
          </div>
          <p class="advice-summary">{{ rec.summary }}</p>

          <div class="price-levels">
            <div class="pl-item">
              <div class="pl-label">建议入场</div>
              <div class="pl-val num accent">{{ rec.entry_low }} ~ {{ rec.entry_high }}</div>
            </div>
            <div class="pl-sep" />
            <div class="pl-item">
              <div class="pl-label">止损位</div>
              <div class="pl-val num down">{{ rec.stop_loss }} <small>(-{{ stopLossPct }}%)</small></div>
            </div>
            <div class="pl-sep" />
            <div class="pl-item">
              <div class="pl-label">目标①</div>
              <div class="pl-val num up">{{ rec.target_1 }} <small>(+{{ target1Pct }}%)</small></div>
            </div>
            <div class="pl-sep" />
            <div class="pl-item">
              <div class="pl-label">目标②</div>
              <div class="pl-val num up">{{ rec.target_2 }} <small>(+{{ target2Pct }}%)</small></div>
            </div>
            <div v-if="rec.hold_days > 0" class="pl-sep" />
            <div v-if="rec.hold_days > 0" class="pl-item">
              <div class="pl-label">预期持仓</div>
              <div class="pl-val num">{{ rec.hold_days }}日</div>
            </div>
          </div>

          <div class="reasons-grid">
            <div class="rg-col">
              <div class="rg-title up">看多理由</div>
              <div v-for="r in (rec.reasons || [])" :key="r" class="rg-item">▸ {{ r }}</div>
            </div>
            <div class="rg-col">
              <div class="rg-title down">风险提示</div>
              <div v-for="r in (rec.risks || [])" :key="r" class="rg-item risk">▸ {{ r }}</div>
            </div>
          </div>
        </div>

        <!-- ③ K线图 -->
        <div class="card chart-card">
          <div class="chart-header">
            <span class="ch-title">K线走势 · 买卖点标注 · 趋势预测</span>
            <div class="ch-legend">
              <span><i class="ldot" style="background:var(--up)"></i> 买入信号</span>
              <span><i class="ldot" style="background:var(--down)"></i> 卖出信号</span>
              <span><i class="ldot" style="background:#94a3b8;opacity:.6"></i> 趋势预测</span>
            </div>
          </div>
          <div ref="chartEl" style="height:460px;width:100%" />
        </div>

        <!-- ④ 关键数据 -->
        <div class="two-col">
          <div class="card data-card">
            <div class="dc-title">关键价位</div>
            <div class="kv-grid">
              <div v-for="item in keyLevels" :key="item.label" class="kv-item">
                <span class="kv-l">{{ item.label }}</span>
                <span class="kv-v num" :class="item.cls">{{ item.val ?? '—' }}</span>
              </div>
            </div>
          </div>
          <div class="card data-card">
            <div class="dc-title">技术指标</div>
            <div class="ind-list">
              <div class="ind-row">
                <span class="ind-l">RSI(14)</span>
                <div class="ind-track">
                  <div class="ind-fill" :style="{ width: Math.min(rsiVal,100)+'%', background: rsiColor }" />
                </div>
                <span class="ind-v num" :style="{ color: rsiColor }">{{ rsiVal }}</span>
              </div>
              <div class="ind-row">
                <span class="ind-l">MACD DIF</span>
                <span class="ind-v num" :class="indicators.macd_dif > 0 ? 'up' : 'down'">{{ indicators.macd_dif }}</span>
              </div>
              <div v-if="indicators.vol_ratio" class="ind-row">
                <span class="ind-l">量比</span>
                <span class="ind-v num" :class="indicators.vol_ratio > 1.5 ? 'up' : ''">{{ indicators.vol_ratio }}x</span>
              </div>
              <div v-if="report.prediction" class="ind-row">
                <span class="ind-l">趋势研判</span>
                <span class="ind-v" :class="report.prediction.trend === '上行' ? 'up' : report.prediction.trend === '下行' ? 'down' : 'flat'">
                  {{ report.prediction.trend }}（R²={{ report.prediction.r_squared }}）
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- ⑤ 资讯 -->
        <div v-if="report.news && report.news.length" class="card news-card">
          <div class="dc-title">最新资讯</div>
          <div class="news-list">
            <a v-for="n in report.news" :key="n.title" :href="n.url || '#'" target="_blank" class="news-item">
              <span class="news-title">{{ n.title }}</span>
              <span class="news-meta">{{ n.source }} · {{ n.publish_time }}</span>
            </a>
          </div>
        </div>

      </div>
    </a-spin>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import { api } from '../api'

const route = useRoute()
const inputCode = ref(route.query.code || '')
const loading = ref(false)
const report = ref(null)
const searchOptions = ref([])
const chartEl = ref(null)
let chartInstance = null
let allStocks = []

// ---- 安全访问辅助 ----
const rec = computed(() => report.value?.analysis?.recommendation ?? {})
const hasRec = computed(() => !!rec.value.action)
const indicators = computed(() => report.value?.analysis?.indicators ?? {})
const rsiVal = computed(() => indicators.value.rsi ?? 50)
const rsiColor = computed(() => rsiVal.value > 75 ? 'var(--up)' : rsiVal.value < 30 ? 'var(--down)' : 'var(--accent)')

// ---- 价位计算 ----
const stopLossPct = computed(() => {
  const e = rec.value.entry_high, s = rec.value.stop_loss
  return (e && s) ? Math.abs(((s - e) / e) * 100).toFixed(1) : '--'
})
const target1Pct = computed(() => {
  const e = rec.value.entry_high, t = rec.value.target_1
  return (e && t) ? (((t - e) / e) * 100).toFixed(1) : '--'
})
const target2Pct = computed(() => {
  const e = rec.value.entry_high, t = rec.value.target_2
  return (e && t) ? (((t - e) / e) * 100).toFixed(1) : '--'
})

const adviceColorClass = computed(() => {
  const a = rec.value.action ?? ''
  if (a.includes('买入')) return 'advice-up'
  if (a.includes('卖出') || a.includes('减持')) return 'advice-down'
  return 'advice-neutral'
})

const pctClass = (v) => v == null ? '' : v > 0 ? 'up' : v < 0 ? 'down' : 'flat'
const fmtPct = (v) => v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(2) + '%'

const snapMeta = computed(() => {
  if (!report.value) return []
  const s = report.value.stock
  return [
    { l:'开盘', v: s.open,   c:'' },
    { l:'最高', v: s.high,   c:'up' },
    { l:'最低', v: s.low,    c:'down' },
    { l:'成交额', v: s.amount ? s.amount + '亿' : '--', c:'' },
    { l:'日期', v: s.latest_date, c:'' },
  ]
})

const keyLevels = computed(() => {
  const a = report.value?.analysis
  const r = rec.value
  if (!a) return []
  return [
    { label:'支撑位',  val: a.levels?.support,    cls:'down' },
    { label:'压力位',  val: a.levels?.resistance,  cls:'up'   },
    { label:'MA5',    val: a.levels?.ma5,          cls:''     },
    { label:'MA10',   val: a.levels?.ma10,         cls:''     },
    { label:'MA20',   val: a.levels?.ma20,         cls:''     },
    { label:'止损',   val: r.stop_loss,             cls:'down' },
    { label:'目标①',  val: r.target_1,             cls:'up'   },
    { label:'目标②',  val: r.target_2,             cls:'up'   },
  ]
})

// ---- 搜索 ----
function onSearch(val) {
  if (!val) { searchOptions.value = []; return }
  searchOptions.value = allStocks
    .filter(s => s.ts_code.split('.')[0].startsWith(val) || s.name.includes(val))
    .slice(0, 8)
    .map(s => ({ value: s.ts_code, label: `${s.ts_code.split('.')[0]}  ${s.name}` }))
}

// ---- 分析 ----
async function analyze(code) {
  if (!code) return
  const ts = code.includes('.') ? code : (code.startsWith('6') ? `${code}.SH` : `${code}.SZ`)
  loading.value = true
  report.value = null
  destroyChart()
  try {
    const res = await api.get(`/api/v1/stock/${ts}/report`)
    report.value = res.data
    await nextTick()
    renderChart()
  } catch (e) {
    console.error('研报加载失败', e)
  } finally {
    loading.value = false
  }
}

// ---- 图表 ----
function destroyChart() {
  if (chartInstance) { chartInstance.dispose(); chartInstance = null }
}

function renderChart() {
  // 安全检查
  if (!chartEl.value) { console.warn('chartEl not ready'); return }
  if (!report.value?.kline) { console.warn('no kline data'); return }

  destroyChart()
  chartInstance = echarts.init(chartEl.value)

  const k = report.value.kline
  const bsp = report.value.analysis?.buy_sell_points ?? []
  const pred = report.value.prediction ?? null

  const allDates = pred ? [...k.dates, ...pred.pred_dates] : [...k.dates]

  // 买卖点 markPoints
  const markPoints = bsp.map(p => ({
    coord: [p.date, p.price],
    value: p.reason,
    itemStyle: { color: p.type === 'buy' ? '#cf1322' : '#389e0d' },
    symbol: p.type === 'buy' ? 'triangle' : 'triangle',
    symbolSize: p.type === 'buy' ? 14 : 14,
    symbolRotate: p.type === 'buy' ? 0 : 180,
    label: { show: false },
  }))

  // 预测数据（拼接 null 占位保持 x 轴对齐）
  const nullFill = k.dates.map(() => null)
  const predClose = pred ? [...nullFill, ...pred.pred_closes] : []
  const predUp    = pred ? [...nullFill, ...pred.pred_upper]  : []
  const predDn    = pred ? [...nullFill, ...pred.pred_lower]  : []

  chartInstance.setOption({
    animation: false,
    backgroundColor: '#ffffff',
    tooltip: {
      trigger: 'axis', axisPointer: { type: 'cross' },
      backgroundColor: '#fff', borderColor: '#e4e8ef',
      textStyle: { color: '#111827', fontSize: 12 },
    },
    legend: {
      data: ['MA5', 'MA10', 'MA20'], top: 4, right: 12,
      textStyle: { color: '#9ca3af', fontSize: 11 }, itemHeight: 8,
    },
    grid: [
      { left: 60, right: 20, top: 36, bottom: 100 },
      { left: 60, right: 20, height: 52, bottom: 38 },
    ],
    xAxis: [
      { type: 'category', data: allDates, gridIndex: 0,
        axisLabel: { show: false }, axisLine: { lineStyle: { color: '#e4e8ef' } }, splitLine: { show: false } },
      { type: 'category', data: allDates, gridIndex: 1,
        axisLabel: { color: '#9ca3af', fontSize: 10 }, axisLine: { lineStyle: { color: '#e4e8ef' } } },
    ],
    yAxis: [
      { scale: true, gridIndex: 0,
        splitLine: { lineStyle: { color: '#f0f2f5' } },
        axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { color: '#9ca3af', fontSize: 10 } },
      { scale: true, gridIndex: 1, splitNumber: 2,
        axisLabel: { color: '#9ca3af', fontSize: 10 },
        axisLine: { show: false }, splitLine: { show: false } },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: [0,1], start: 30, end: 100 },
      { type: 'slider', xAxisIndex: [0,1], bottom: 4, height: 20, start: 30, end: 100,
        borderColor: '#e4e8ef', fillerColor: 'rgba(22,119,255,.08)',
        handleStyle: { color: '#1677ff' }, textStyle: { color: '#9ca3af' } },
    ],
    series: [
      {
        name: 'K线', type: 'candlestick', xAxisIndex: 0, yAxisIndex: 0,
        data: k.candles,
        itemStyle: { color: '#cf1322', color0: '#389e0d', borderColor: '#cf1322', borderColor0: '#389e0d' },
        markPoint: { data: markPoints },
      },
      { name: 'MA5',  type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: k.ma5,
        smooth: true, lineStyle: { width: 1 }, showSymbol: false, color: '#f59e0b' },
      { name: 'MA10', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: k.ma10,
        smooth: true, lineStyle: { width: 1 }, showSymbol: false, color: '#1677ff' },
      { name: 'MA20', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: k.ma20,
        smooth: true, lineStyle: { width: 1 }, showSymbol: false, color: '#7c3aed' },
      ...(pred ? [
        { name: '趋势预测', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: predClose,
          smooth: true, lineStyle: { width: 2, type: 'dashed', color: '#94a3b8' },
          showSymbol: false,
          areaStyle: { color: new echarts.graphic.LinearGradient(0,0,0,1, [
            { offset: 0, color: 'rgba(148,163,184,.12)' },
            { offset: 1, color: 'rgba(148,163,184,.02)' }
          ])},
        },
        { name: '上界', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: predUp,
          lineStyle: { width: 1, type: 'dotted', color: 'rgba(207,19,34,.3)' }, showSymbol: false },
        { name: '下界', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: predDn,
          lineStyle: { width: 1, type: 'dotted', color: 'rgba(56,158,13,.3)' }, showSymbol: false },
      ] : []),
      {
        name: '成交量', type: 'bar', xAxisIndex: 1, yAxisIndex: 1,
        data: k.volumes,
        itemStyle: {
          color: (p) => {
            const c = k.candles[p.dataIndex]
            return c ? (c[1] >= c[0] ? 'rgba(207,19,34,.6)' : 'rgba(56,158,13,.6)') : 'rgba(148,163,184,.4)'
          }
        },
      },
    ],
  })
}

onMounted(async () => {
  const res = await api.get('/api/v1/stock/list').catch(() => null)
  if (res) allStocks = res.data
  if (inputCode.value) analyze(inputCode.value)
})

onBeforeUnmount(() => destroyChart())
</script>

<style scoped>
.page-stack { display:flex; flex-direction:column; gap:var(--gap); }

/* 搜索 */
.search-row { display:flex; align-items:center; gap:12px; padding: 14px 16px; flex-wrap:wrap; }
.hint { font-size:11px; color:var(--text-3); }

/* 空状态 */
.empty-state { display:flex; flex-direction:column; align-items:center; padding:80px 20px; gap:10px; text-align:center; }
.es-icon { font-size:44px; color:var(--text-3); }
.es-title { font-size:18px; font-weight:600; color:var(--text-2); }
.es-desc { font-size:13px; color:var(--text-3); }
.es-tags { display:flex; gap:8px; margin-top:8px; flex-wrap:wrap; justify-content:center; }
.es-tags span { font-size:12px; color:var(--accent); background:var(--accent-bg); padding:3px 10px; border-radius:20px; }

/* 快照卡 */
.snap-card { padding:16px 20px; display:flex; align-items:center; gap:20px; flex-wrap:wrap; }
.snap-main { display:flex; align-items:baseline; gap:8px; flex:1; min-width:0; }
.snap-name { font-size:20px; font-weight:700; color:var(--text-1); white-space:nowrap; }
.snap-code { font-size:12px; color:var(--text-3); }
.snap-tag { font-size:11px; color:var(--text-3); background:var(--bg-3); padding:2px 8px; border-radius:4px; white-space:nowrap; }
.snap-price-group { display:flex; align-items:baseline; gap:8px; }
.snap-price { font-size:30px; font-weight:700; }
.snap-pct   { font-size:15px; font-weight:600; }
.snap-meta  { display:flex; gap:20px; flex-wrap:wrap; }
.sm { display:flex; flex-direction:column; gap:2px; }
.sm-l { font-size:10px; color:var(--text-3); }
.sm-v { font-size:13px; color:var(--text-2); }

/* 操作建议 */
.advice-card { padding:20px 24px; border-top:3px solid var(--border); }
.advice-up      { border-top-color:var(--up); }
.advice-down    { border-top-color:var(--down); }
.advice-neutral { border-top-color:var(--accent); }

.advice-head { display:flex; align-items:center; gap:10px; margin-bottom:12px; }
.action-badge { font-size:15px; font-weight:700; padding:4px 14px; border-radius:4px; }
.advice-up   .action-badge { color:var(--up); background:rgba(207,19,34,.08); }
.advice-down .action-badge { color:var(--down); background:rgba(56,158,13,.08); }
.advice-neutral .action-badge { color:var(--accent); background:var(--accent-bg); }
.conf-tag, .rr-tag { font-size:11px; color:var(--text-3); background:var(--bg-3); padding:3px 8px; border-radius:4px; }

.advice-summary { font-size:14px; color:var(--text-2); margin-bottom:20px; line-height:1.7; padding:10px 14px; background:var(--bg-3); border-radius:4px; border-left:3px solid var(--border-2); }

.price-levels { display:flex; gap:0; margin-bottom:20px; padding-bottom:20px; border-bottom:1px solid var(--border); flex-wrap:wrap; }
.pl-item { display:flex; flex-direction:column; gap:4px; padding:0 20px; }
.pl-item:first-child { padding-left:0; }
.pl-sep { width:1px; background:var(--border); margin:4px 0; flex-shrink:0; }
.pl-label { font-size:10px; color:var(--text-3); text-transform:uppercase; letter-spacing:.5px; }
.pl-val { font-size:16px; font-weight:600; }
.pl-val small { font-size:11px; font-weight:400; color:var(--text-3); }

.reasons-grid { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
.rg-col { display:flex; flex-direction:column; gap:6px; }
.rg-title { font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.5px; margin-bottom:4px; }
.rg-item { font-size:12px; color:var(--text-2); padding:5px 0; border-bottom:1px solid var(--border); line-height:1.5; }
.rg-item.risk { color:var(--text-3); }
.rg-item:last-child { border-bottom:none; }

/* 图表 */
.chart-card { padding:12px 16px; }
.chart-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:8px; }
.ch-title { font-size:12px; font-weight:600; color:var(--text-2); }
.ch-legend { display:flex; gap:12px; font-size:11px; color:var(--text-3); }
.ch-legend span { display:flex; align-items:center; gap:4px; }
.ldot { display:inline-block; width:8px; height:8px; border-radius:50%; }

/* 双列 */
.two-col { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.data-card { padding:16px 20px; }
.dc-title { font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.5px; color:var(--text-3); margin-bottom:14px; }

/* 关键价位 */
.kv-grid { display:grid; grid-template-columns:1fr 1fr; gap:0; }
.kv-item { display:flex; justify-content:space-between; align-items:center; padding:8px 0; border-bottom:1px solid var(--border); }
.kv-item:nth-last-child(-n+2) { border-bottom:none; }
.kv-l { font-size:12px; color:var(--text-3); }
.kv-v { font-size:13px; font-weight:500; color:var(--text-2); }

/* 技术指标 */
.ind-list { display:flex; flex-direction:column; gap:12px; }
.ind-row { display:flex; align-items:center; gap:10px; }
.ind-l { font-size:11px; color:var(--text-3); width:72px; flex-shrink:0; }
.ind-track { flex:1; height:4px; background:var(--bg-3); border-radius:2px; overflow:hidden; }
.ind-fill { height:100%; border-radius:2px; transition:width .4s; }
.ind-v { font-size:12px; font-weight:500; min-width:40px; text-align:right; color:var(--text-2); }

/* 资讯 */
.news-card { padding:16px 20px; }
.news-list { display:flex; flex-direction:column; }
.news-item { display:flex; justify-content:space-between; align-items:baseline; gap:16px; padding:9px 0; border-bottom:1px solid var(--border); text-decoration:none; }
.news-item:last-child { border-bottom:none; }
.news-item:hover .news-title { color:var(--accent); }
.news-title { font-size:13px; color:var(--text-2); flex:1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.news-meta { font-size:11px; color:var(--text-3); white-space:nowrap; flex-shrink:0; }
</style>
