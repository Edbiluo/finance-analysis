<template>
  <div class="page-stack">
    <a-spin :spinning="loading" class="stack-spin">

      <!-- 市场情绪主卡 -->
      <div class="card hero-card">
        <div class="hero-head">
          <div>
            <h2 class="section-title">市场今日情绪</h2>
            <p class="section-sub">沪深300 + 中证500 · {{ stats.latest_date || '--' }}</p>
          </div>
          <div class="pct-badge">
            <span class="pct-num num up">{{ advancePct }}%</span>
            <span class="pct-label">上涨占比</span>
          </div>
        </div>

        <!-- 涨跌进度条 -->
        <div class="breadth-bar" role="progressbar">
          <div class="bar-up"   :style="{ flex: stats.advance || 1 }" title="上涨" />
          <div class="bar-flat" :style="{ flex: stats.flat    || 0 }" title="平盘" />
          <div class="bar-dn"   :style="{ flex: stats.decline || 1 }" title="下跌" />
        </div>

        <!-- 数字统计 -->
        <div class="breadth-stats">
          <div class="bs-item">
            <span class="bs-val num up">{{ stats.advance }}</span>
            <span class="bs-lbl">上涨</span>
          </div>
          <div class="bs-div" />
          <div class="bs-item">
            <span class="bs-val num flat">{{ stats.flat }}</span>
            <span class="bs-lbl">平盘</span>
          </div>
          <div class="bs-div" />
          <div class="bs-item">
            <span class="bs-val num down">{{ stats.decline }}</span>
            <span class="bs-lbl">下跌</span>
          </div>
          <div class="bs-div" />
          <div class="bs-item">
            <span class="bs-val num" style="color:var(--accent)">{{ stats.total_stocks }}</span>
            <span class="bs-lbl">监控标的</span>
          </div>
        </div>
      </div>

      <!-- 涨跌榜 -->
      <div class="rank-grid">
        <div class="card rank-card">
          <h3 class="rank-hd up-hd">涨幅榜 TOP 5</h3>
          <table class="rank-tbl">
            <tbody>
              <tr
                v-for="(item, i) in stats.top_gainers" :key="item.ts_code"
                class="rank-row" @click="go(item.ts_code)"
              >
                <td class="col-rank num">{{ i + 1 }}</td>
                <td class="col-name">
                  <span class="sname">{{ item.name }}</span>
                  <span class="scode num">{{ item.ts_code.split('.')[0] }}</span>
                </td>
                <td class="col-price num">{{ item.close }}</td>
                <td class="col-pct num up">+{{ item.pct_chg }}%</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="card rank-card">
          <h3 class="rank-hd dn-hd">跌幅榜 TOP 5</h3>
          <table class="rank-tbl">
            <tbody>
              <tr
                v-for="(item, i) in stats.top_losers" :key="item.ts_code"
                class="rank-row" @click="go(item.ts_code)"
              >
                <td class="col-rank num">{{ i + 1 }}</td>
                <td class="col-name">
                  <span class="sname">{{ item.name }}</span>
                  <span class="scode num">{{ item.ts_code.split('.')[0] }}</span>
                </td>
                <td class="col-price num">{{ item.close }}</td>
                <td class="col-pct num down">{{ item.pct_chg }}%</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- 数据说明 -->
      <p class="footnote">
        历史日线共 <strong class="num">{{ (stats.total_daily_rows || 0).toLocaleString() }}</strong> 条，
        覆盖沪深300 + 中证500，最新交易日 {{ stats.latest_date }}
      </p>

    </a-spin>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'

const router = useRouter()
const loading = ref(false)
const stats = ref({
  total_stocks: 0, total_daily_rows: 0, latest_date: null,
  advance: 0, decline: 0, flat: 0, top_gainers: [], top_losers: [],
})

const total = computed(() => (stats.value.advance + stats.value.decline + stats.value.flat) || 1)
const advancePct = computed(() => ((stats.value.advance / total.value) * 100).toFixed(1))

function go(ts) { router.push({ name: 'analysis', query: { code: ts } }) }

onMounted(async () => {
  loading.value = true
  try { stats.value = (await api.get('/api/v1/stock/market/stats')).data }
  finally { loading.value = false }
})
</script>

<style scoped>
/* 页面容器：纵向堆叠，统一间距 */
.page-stack { display: flex; flex-direction: column; gap: var(--gap); }

/* 让 a-spin 包装层不打断 flex gap */
:deep(.ant-spin-nested-loading),
:deep(.ant-spin-container) {
  display: contents;
}

/* ---- 情绪卡 ---- */
.hero-card { padding: 24px; }

.hero-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 20px;
}
.section-title { font-size: 15px; font-weight: 700; color: var(--text-1); margin: 0 0 4px; }
.section-sub   { font-size: 12px; color: var(--text-3); margin: 0; }

.pct-badge { text-align: right; }
.pct-num   { display: block; font-size: 32px; font-weight: 700; line-height: 1; }
.pct-label { display: block; font-size: 11px; color: var(--text-3); margin-top: 4px; }

.breadth-bar {
  display: flex;
  height: 8px;
  border-radius: 4px;
  overflow: hidden;
  gap: 2px;
  margin-bottom: 20px;
}
.bar-up   { background: var(--up);   border-radius: 4px 0 0 4px; min-width: 4px; transition: flex .5s ease; }
.bar-flat { background: #d1d9e0; min-width: 2px; }
.bar-dn   { background: var(--down); border-radius: 0 4px 4px 0; min-width: 4px; transition: flex .5s ease; }

.breadth-stats { display: flex; align-items: center; gap: 0; }
.bs-item       { flex: 1; text-align: center; }
.bs-val        { display: block; font-size: 26px; font-weight: 700; line-height: 1.1; }
.bs-lbl        { display: block; font-size: 11px; color: var(--text-3); margin-top: 5px; }
.bs-div        { width: 1px; height: 40px; background: var(--border); flex-shrink: 0; }

/* ---- 涨跌榜 ---- */
.rank-grid { display: grid; grid-template-columns: 1fr 1fr; gap: var(--gap); }
.rank-card { padding: 20px 24px; }

.rank-hd {
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: .5px;
  margin: 0 0 14px;
}
.up-hd { color: var(--up); }
.dn-hd { color: var(--down); }

.rank-tbl { width: 100%; border-collapse: collapse; }
.rank-row { cursor: pointer; }
.rank-row:hover td { background: var(--hover-bg); }
.rank-row td { padding: 9px 0; border-bottom: 1px solid var(--border); vertical-align: middle; }
.rank-row:last-child td { border-bottom: none; }

.col-rank  { width: 24px; font-size: 11px; color: var(--text-3); padding-right: 8px !important; }
.col-name  { }
.sname     { display: block; font-size: 13px; font-weight: 600; color: var(--text-1); }
.scode     { display: block; font-size: 11px; color: var(--text-3); margin-top: 1px; }
.col-price { width: 70px; text-align: right; font-size: 12px; color: var(--text-2); }
.col-pct   { width: 80px; text-align: right; font-size: 14px; font-weight: 700; }

/* ---- 脚注 ---- */
.footnote { font-size: 11px; color: var(--text-3); margin: 0; }
.footnote strong { color: var(--text-2); }
</style>
