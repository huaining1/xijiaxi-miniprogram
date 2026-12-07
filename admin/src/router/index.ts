import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { getToken } from '@/api/http'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/',
    component: () => import('@/layouts/AdminLayout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/views/DashboardView.vue'),
        meta: { title: '数据看板' },
      },
      {
        path: 'audits/profiles',
        name: 'profile-audits',
        component: () => import('@/views/ProfileAuditsView.vue'),
        meta: { title: '资料审核' },
      },
      {
        path: 'audits/realnames',
        name: 'realname-audits',
        component: () => import('@/views/RealnameAuditsView.vue'),
        meta: { title: '实名认证审核' },
      },
      {
        path: 'matchmakers',
        name: 'matchmakers',
        component: () => import('@/views/MatchmakersView.vue'),
        meta: { title: '红娘与阶梯分佣' },
      },
      {
        path: 'store',
        name: 'store',
        component: () => import('@/views/StoreView.vue'),
        meta: { title: '商品与订单' },
      },
      {
        path: 'withdrawals',
        name: 'withdrawals',
        component: () => import('@/views/WithdrawalsView.vue'),
        meta: { title: '提现与打款' },
      },
      {
        path: 'reports',
        name: 'reports',
        component: () => import('@/views/ReportsView.vue'),
        meta: { title: '举报处置' },
      },
      {
        path: 'settings',
        name: 'settings',
        component: () => import('@/views/SettingsView.vue'),
        meta: { title: '系统配置' },
      },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})

router.beforeEach((to) => {
  const loggedIn = Boolean(getToken())
  if (to.meta.public === true) {
    if (loggedIn && to.path === '/login') return '/dashboard'
    return true
  }
  if (!loggedIn) {
    return {
      path: '/login',
      query: to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : {},
    }
  }
  return true
})

router.afterEach((to) => {
  const title = typeof to.meta.title === 'string' ? to.meta.title : '运营管理后台'
  document.title = `${title} · 喜+喜`
})

export default router
