import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../views/Login.vue'), meta: { public: true } },
  { path: '/register', name: 'Register', component: () => import('../views/Register.vue'), meta: { public: true } },
  { path: '/', name: 'Dashboard', component: () => import('../views/Dashboard.vue') },
  { path: '/holdings', name: 'Holdings', component: () => import('../views/Holdings.vue') },
  { path: '/profits', name: 'Profits', component: () => import('../views/ProfitCalendar.vue') },
  { path: '/fund/:code', name: 'FundDetail', component: () => import('../views/FundDetail.vue') },
  { path: '/admin', name: 'Admin', component: () => import('../views/AdminUsers.vue') },
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.token) {
    next('/login')
  } else {
    next()
  }
})

export default router
