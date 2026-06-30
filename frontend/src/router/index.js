import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', name: 'dashboard', component: () => import('../views/Dashboard.vue') },
  { path: '/picker', name: 'picker', component: () => import('../views/Picker.vue') },
  { path: '/analysis', name: 'analysis', component: () => import('../views/Analysis.vue') },
  { path: '/backtest', name: 'backtest', component: () => import('../views/Backtest.vue') },
  { path: '/monitor', name: 'monitor', component: () => import('../views/Monitor.vue') },
  { path: '/short-term', name: 'shortTerm', component: () => import('../views/ShortTerm.vue') },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
