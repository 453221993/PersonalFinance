<template>
  <div class="app">
    <el-header v-if="auth.isLoggedIn" class="app-header">
      <router-link to="/" class="nav-brand">
        <span class="brand-dot"></span>
        <span>个人理财监控</span>
      </router-link>
      <el-menu mode="horizontal" :router="true" :default-active="$route.path" class="nav-menu">
        <el-menu-item index="/">首页</el-menu-item>
        <el-menu-item index="/holdings">持仓管理</el-menu-item>
        <el-menu-item index="/profits">收益日历</el-menu-item>
        <el-menu-item v-if="auth.isAdmin" index="/admin">用户管理</el-menu-item>
      </el-menu>
      <div class="nav-user">
        <span class="nav-user-name">{{ auth.user?.username }}</span>
        <el-button type="primary" text @click="handleLogout">退出</el-button>
      </div>
    </el-header>
    <main class="app-main" :class="{ 'has-header': auth.isLoggedIn }">
      <router-view v-slot="{ Component }">
        <transition name="page" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const router = useRouter()

if (auth.token) auth.fetchUser()

function handleLogout() {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.app {
  min-height: 100vh;
}

.app-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  background: rgba(10, 14, 26, 0.7);
  backdrop-filter: var(--blur-lg);
  -webkit-backdrop-filter: var(--blur-lg);
  border-bottom: 1px solid var(--border-subtle);
  padding: 0 var(--space-6);
  height: 60px !important;
}

.nav-brand {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--text-md);
  font-weight: var(--weight-semibold);
  margin-right: var(--space-8);
  color: var(--text-primary);
  text-decoration: none;
  letter-spacing: 0.3px;
  transition: color var(--duration-fast) var(--ease-out);
}
.nav-brand:hover {
  color: var(--accent);
}
.brand-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: var(--radius-full);
  background: var(--accent);
  box-shadow: 0 0 12px var(--accent-glow);
  animation: pulseGlow 2.4s ease-in-out infinite;
}

.nav-menu {
  flex: 1;
  border-bottom: none !important;
  background: transparent !important;
}
.nav-menu :deep(.el-menu-item) {
  color: var(--text-muted) !important;
  font-weight: var(--weight-regular);
  border-bottom: 2px solid transparent !important;
  transition: color var(--duration-fast) var(--ease-out),
    background var(--duration-fast) var(--ease-out);
}
.nav-menu.el-menu--horizontal :deep(.el-menu-item.is-active) {
  color: var(--accent) !important;
  background: var(--accent-soft) !important;
  border-bottom: 2px solid var(--accent) !important;
}
.nav-menu.el-menu--horizontal :deep(.el-menu-item):hover {
  background: var(--bg-glass) !important;
  color: var(--text-primary) !important;
}
.nav-menu.el-menu--horizontal :deep(.el-menu-item:not(.is-disabled):focus) {
  background: transparent !important;
}

.nav-user {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  color: var(--text-muted);
  font-size: var(--text-sm);
}
.nav-user-name {
  padding: 4px 10px;
  border-radius: var(--radius-full);
  background: var(--bg-glass);
  border: 1px solid var(--border-subtle);
  color: var(--text-secondary);
}

.app-main {
  padding: var(--space-6);
  max-width: 1200px;
  margin: 0 auto;
}
.app-main.has-header {
  padding-top: calc(60px + var(--space-6));
}

/* 路由切换过渡 */
.page-enter-active,
.page-leave-active {
  transition: opacity var(--duration-base) var(--ease-out),
    transform var(--duration-base) var(--ease-out);
}
.page-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.page-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
