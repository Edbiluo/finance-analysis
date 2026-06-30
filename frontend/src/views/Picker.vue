<template>
  <div class="page-stack">

    <!-- 工具栏 -->
    <div class="card toolbar-card">
      <a-input-search
        v-model:value="searchText"
        placeholder="搜索代码 / 名称"
        style="width: 200px"
        @input="applyFilter"
        allow-clear
      />
      <a-select v-model:value="sortBy" style="width: 160px" @change="applyFilter">
        <a-select-option value="pct_desc">涨幅从高到低</a-select-option>
        <a-select-option value="pct_asc">跌幅从高到低</a-select-option>
        <a-select-option value="amount_desc">成交额从高到低</a-select-option>
        <a-select-option value="code_asc">代码升序</a-select-option>
      </a-select>
      <a-segmented
        v-model:value="market"
        :options="['全部', '沪市', '深市']"
        @change="applyFilter"
      />
      <div class="toolbar-summary">
        共 <strong>{{ filtered.length }}</strong> 只 ·
        <span class="up">涨 {{ upCount }}</span> ·
        <span class="down">跌 {{ dnCount }}</span>
      </div>
    </div>

    <!-- 表格 -->
    <div class="card">
      <a-table
        :columns="columns"
        :data-source="filtered"
        :loading="loading"
        row-key="ts_code"
        :pagination="{ pageSize: 20, showSizeChanger: false, size: 'small' }"
        size="middle"
        :scroll="{ y: 'calc(100vh - 230px)' }"
      >
        <template #bodyCell="{ column, record }">
          <template v-if="column.key === 'ts_code'">
            <span class="code-cell num">{{ record.ts_code.split('.')[0] }}</span>
          </template>
          <template v-if="column.key === 'close'">
            <span class="num" :class="pctCls(record.pct_chg)">{{ record.close ?? '—' }}</span>
          </template>
          <template v-if="column.key === 'pct_chg'">
            <span class="pct-cell num" :class="pctCls(record.pct_chg)">
              {{ fmtPct(record.pct_chg) }}
            </span>
          </template>
          <template v-if="column.key === 'amount'">
            <span class="num muted">{{ record.amount != null ? record.amount + '亿' : '—' }}</span>
          </template>
          <template v-if="column.key === 'action'">
            <a class="link-btn" @click="go(record.ts_code)">研报 →</a>
          </template>
        </template>
      </a-table>
    </div>

  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'

const router = useRouter()
const loading = ref(false)
const all = ref([])
const filtered = ref([])
const searchText = ref('')
const sortBy = ref('pct_desc')
const market = ref('全部')

const upCount = computed(() => filtered.value.filter(s => s.pct_chg > 0).length)
const dnCount = computed(() => filtered.value.filter(s => s.pct_chg < 0).length)

const columns = [
  { title: '代码',   key: 'ts_code', dataIndex: 'ts_code', width: 80 },
  { title: '名称',   key: 'name',    dataIndex: 'name',    width: 100 },
  { title: '最新价', key: 'close',   dataIndex: 'close',   width: 90,  align: 'right' },
  { title: '涨跌幅', key: 'pct_chg', dataIndex: 'pct_chg', width: 100, align: 'right' },
  { title: '成交额', key: 'amount',  dataIndex: 'amount',  width: 90,  align: 'right' },
  { title: '行业',   key: 'industry',dataIndex: 'industry',width: 100,
    customRender: ({ text }) => text || '—' },
  { title: '',       key: 'action',  width: 70,  align: 'right' },
]

const pctCls  = (v) => v == null ? '' : v > 0 ? 'up' : v < 0 ? 'down' : 'flat'
const fmtPct  = (v) => v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(2) + '%'

function applyFilter() {
  const q = searchText.value.trim().toLowerCase()
  const m = market.value
  let list = all.value.filter(s => {
    const matchQ = !q || s.ts_code.split('.')[0].startsWith(q) || s.name.includes(q)
    const matchM = m === '全部' || (m === '沪市' ? s.market === 'SH' : s.market === 'SZ')
    return matchQ && matchM
  })
  list.sort((a, b) => {
    if (sortBy.value === 'pct_desc')    return (b.pct_chg ?? -99) - (a.pct_chg ?? -99)
    if (sortBy.value === 'pct_asc')     return (a.pct_chg ?? 99)  - (b.pct_chg ?? 99)
    if (sortBy.value === 'amount_desc') return (b.amount   ?? 0)   - (a.amount   ?? 0)
    return a.ts_code.localeCompare(b.ts_code)
  })
  filtered.value = list
}

function go(ts) { router.push({ name: 'analysis', query: { code: ts } }) }

onMounted(async () => {
  loading.value = true
  try { all.value = (await api.get('/api/v1/stock/list')).data; applyFilter() }
  finally { loading.value = false }
})
</script>

<style scoped>
.page-stack { display: flex; flex-direction: column; gap: var(--gap); }

.toolbar-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  flex-wrap: wrap;
}
.toolbar-summary { margin-left: auto; font-size: 12px; color: var(--text-3); }
.toolbar-summary strong { color: var(--text-2); font-weight: 600; }

.code-cell { font-size: 12px; color: var(--text-2); }
.muted     { color: var(--text-3); font-size: 12px; }
.pct-cell  { font-size: 13px; font-weight: 700; display: inline-block; min-width: 72px; text-align: right; }
.link-btn  { font-size: 12px; color: var(--accent); cursor: pointer; white-space: nowrap; }
.link-btn:hover { opacity: .75; }
</style>
