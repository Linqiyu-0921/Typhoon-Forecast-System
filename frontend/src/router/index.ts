import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'Home',
      component: () => import('@/views/HomeView.vue'),
      meta: { title: '实时监控' }
    },
    {
      path: '/history',
      name: 'History',
      component: () => import('@/views/HistoryView.vue'),
      meta: { title: '历史查询' }
    },
    {
      path: '/analysis',
      name: 'Analysis',
      component: () => import('@/views/AnalysisView.vue'),
      meta: { title: '深度分析' }
    },
    {
      path: '/compare',
      name: 'Compare',
      component: () => import('@/views/CompareView.vue'),
      meta: { title: '预报对比' }
    }
  ]
})

router.beforeEach((to) => {
  document.title = `${to.meta.title || '台风预报系统'} - WebGIS台风预报系统`
})

export default router