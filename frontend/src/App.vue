<template>
  <a-config-provider>
    <div class="layout">

      <!-- 侧边栏：深色，与顶栏形成统一的"外框" -->
      <aside class="sidebar">
        <div class="sidebar-logo">
          <span class="logo-icon">📈</span>
          <span class="logo-name">量化盯盘</span>
        </div>

        <nav class="nav">
          <router-link
            v-for="item in navItems" :key="item.to"
            :to="item.to"
            class="nav-item"
            :class="{ active: $route.name === item.name }"
          >
            <component :is="item.icon" class="nav-icon-comp" />
            <span>{{ item.label }}</span>
          </router-link>
        </nav>

        <div class="sidebar-footer">
          <span>数据仅供参考，不构成投资建议</span>
        </div>
      </aside>

      <!-- 右侧主区域 -->
      <div class="main-area">
        <!-- 顶栏：与侧边栏同色，形成完整外框 -->
        <header class="topbar">
          <span class="page-title">{{ pageTitle }}</span>
          <span class="topbar-right">
            <span class="clock num">{{ clock }}</span>
          </span>
        </header>

        <!-- 内容区：白色卡片浮在浅色页面上 -->
        <main class="page-content">
          <router-view />
        </main>
      </div>

    </div>
  </a-config-provider>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  BarChartOutlined,
  UnorderedListOutlined,
  FileSearchOutlined,
  LineChartOutlined,
  BellOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons-vue'

const route = useRoute()
const clock = ref('')

const navItems = [
  { to: '/',           name: 'dashboard',  icon: BarChartOutlined,       label: '大盘概览' },
  { to: '/picker',     name: 'picker',     icon: UnorderedListOutlined,  label: '股票筛选' },
  { to: '/analysis',   name: 'analysis',   icon: FileSearchOutlined,     label: '个股研报' },
  { to: '/backtest',   name: 'backtest',   icon: LineChartOutlined,      label: '策略回测' },
  { to: '/short-term', name: 'shortTerm',  icon: ThunderboltOutlined,    label: '短线交易' },
  { to: '/monitor',    name: 'monitor',    icon: BellOutlined,           label: '盯盘监控' },
]

const pageMap = {
  dashboard: '大盘概览', picker: '股票筛选',
  analysis: '个股研报', backtest: '策略回测',
  shortTerm: '短线交易', monitor: '盯盘监控',
}
const pageTitle = computed(() => pageMap[route.name] || '量化盯盘')

let timer
onMounted(() => {
  const tick = () => {
    clock.value = new Date().toLocaleString('zh-CN', { hour12: false })
  }
  tick()
  timer = setInterval(tick, 1000)
})
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
/* ---- 总体布局 ---- */
.layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

/* ---- 侧边栏 ---- */
.sidebar {
  width: 200px;
  flex-shrink: 0;
  background: var(--sidebar-bg);
  display: flex;
  flex-direction: column;
}

.sidebar-logo {
  height: 52px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 20px;
  border-bottom: 1px solid rgba(255,255,255,.06);
}
.logo-icon { font-size: 20px; }
.logo-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-inv);
  letter-spacing: .3px;
}

.nav { flex: 1; padding: 12px 8px; display: flex; flex-direction: column; gap: 2px; }
.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 6px;
  color: var(--text-inv-2);
  text-decoration: none;
  font-size: 13px;
  font-weight: 500;
  transition: background .15s, color .15s;
}
.nav-item:hover  { background: rgba(255,255,255,.07); color: var(--text-inv); }
.nav-item.active { background: rgba(255,255,255,.12); color: #fff; }
.nav-icon-comp   { font-size: 15px !important; flex-shrink: 0; }

.sidebar-footer {
  padding: 12px 16px;
  font-size: 10px;
  color: rgba(255,255,255,.2);
  border-top: 1px solid rgba(255,255,255,.06);
  line-height: 1.5;
}

/* ---- 右侧主区域 ---- */
.main-area { flex: 1; display: flex; flex-direction: column; overflow: hidden; min-width: 0; }

/* ---- 顶栏（与侧边栏同色，形成整体外框） ---- */
.topbar {
  height: 52px;
  flex-shrink: 0;
  background: var(--topbar-bg);
  border-bottom: 1px solid rgba(255,255,255,.06);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}
.page-title { font-size: 14px; font-weight: 600; color: var(--text-inv); }
.clock      { font-size: 12px; color: var(--text-inv-2); }

/* ---- 内容区 ---- */
.page-content {
  flex: 1;
  overflow-y: auto;
  padding: var(--gap);
  background: var(--page-bg);
}
</style>
