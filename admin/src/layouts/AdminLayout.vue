<script setup lang="ts">
import { computed, watch, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import {
  DataAnalysis,
  DocumentChecked,
  Goods,
  Medal,
  Postcard,
  Setting,
  SwitchButton,
  Wallet,
  WarningFilled,
} from '@element-plus/icons-vue'
import type { Component } from 'vue'
import { clearSession, getSession } from '@/api/http'
import { badgeState, refreshBadges } from '@/stores/badges'

interface MenuItem {
  path: string
  label: string
  icon: Component
  count?: () => number
}

const route = useRoute()
const router = useRouter()
const navOpen = ref(false)
const session = getSession()
const adminLabel = session?.userId ? `管理员 #${session.userId}` : '管理员'
const pageTitle = computed(() => (typeof route.meta.title === 'string' ? route.meta.title : '运营管理后台'))

const menus: MenuItem[] = [
  { path: '/dashboard', label: '数据看板', icon: DataAnalysis },
  { path: '/audits/profiles', label: '资料审核', icon: DocumentChecked, count: () => badgeState.pending_profiles },
  { path: '/audits/realnames', label: '实名认证', icon: Postcard, count: () => badgeState.pending_realnames },
  { path: '/matchmakers', label: '红娘分佣', icon: Medal, count: () => badgeState.pending_matchmakers },
  { path: '/store', label: '商品订单', icon: Goods },
  { path: '/withdrawals', label: '提现打款', icon: Wallet, count: () => badgeState.pending_withdrawals },
  { path: '/reports', label: '举报处置', icon: WarningFilled, count: () => badgeState.pending_reports },
  { path: '/settings', label: '系统配置', icon: Setting },
]

watch(
  () => route.path,
  () => {
    navOpen.value = false
    void refreshBadges().catch(() => undefined)
  },
  { immediate: true },
)

async function logout() {
  try {
    await ElMessageBox.confirm('确定退出当前管理员账号？', '退出登录', {
      confirmButtonText: '退出',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  clearSession()
  await router.replace('/login')
}
</script>

<template>
  <div class="shell">
    <div v-if="navOpen" class="mask" @click="navOpen = false" />
    <aside class="sidebar" :class="{ open: navOpen }">
      <div class="brand">
        <span class="mark">喜</span>
        <div>
          <strong>喜+喜</strong>
          <small>运营管理后台</small>
        </div>
      </div>
      <el-menu :default-active="route.path" router class="menu">
        <el-menu-item v-for="item in menus" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <span class="menu-label">{{ item.label }}</span>
          <em v-if="item.count && item.count() > 0" class="nav-count">{{ item.count() > 99 ? '99+' : item.count() }}</em>
        </el-menu-item>
      </el-menu>
    </aside>
    <div class="main">
      <header class="topbar">
        <div class="top-title">
          <button class="nav-toggle" type="button" @click="navOpen = !navOpen">菜单</button>
          <div>
            <p class="crumb">喜+喜运营后台</p>
            <h1>{{ pageTitle }}</h1>
          </div>
        </div>
        <div class="top-actions">
          <span class="who">{{ adminLabel }}</span>
          <el-button plain @click="logout">
            <el-icon><SwitchButton /></el-icon>
            退出
          </el-button>
        </div>
      </header>
      <section class="content">
        <router-view />
      </section>
    </div>
  </div>
</template>

<style scoped>
.shell {
  min-height: 100vh;
  display: flex;
  background: var(--xjx-paper);
}
.sidebar {
  width: 240px;
  flex: none;
  background: linear-gradient(180deg, #3c161e 0%, #2a1016 100%);
  color: #fff;
  display: flex;
  flex-direction: column;
}
.brand {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 22px 18px 8px;
}
.mark {
  width: 42px;
  height: 42px;
  border-radius: 13px;
  background: #e11d48;
  display: grid;
  place-items: center;
  font-weight: 700;
  font-size: 22px;
}
.brand strong {
  display: block;
  font-size: 18px;
  letter-spacing: 0.04em;
}
.brand small {
  display: block;
  margin-top: 2px;
  color: #e7b7c1;
  font-size: 12px;
}
.menu {
  border-right: none;
  background: transparent;
  padding: 8px 0 24px;
  flex: 1;
}
.menu-label {
  flex: 1;
}
.nav-count {
  margin-left: 8px;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #fff;
  color: #e11d48;
  font-style: normal;
  font-size: 12px;
  line-height: 18px;
  text-align: center;
}
.main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}
.topbar {
  height: 68px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  background: rgba(255, 247, 246, 0.92);
  border-bottom: 1px solid var(--xjx-line);
  position: sticky;
  top: 0;
  z-index: 10;
}
.top-title,
.top-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}
.crumb {
  margin: 0;
  color: var(--xjx-muted);
  font-size: 12px;
}
.topbar h1 {
  margin: 0;
  font-size: 18px;
  line-height: 1.3;
}
.who {
  color: var(--xjx-muted);
  font-size: 13px;
}
.content {
  flex: 1;
  padding: 20px 24px 32px;
}
.nav-toggle,
.mask {
  display: none;
}
@media (max-width: 900px) {
  .sidebar {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 30;
    transform: translateX(-105%);
    transition: transform 0.2s ease;
  }
  .sidebar.open {
    transform: none;
  }
  .mask {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(42, 16, 22, 0.45);
    z-index: 25;
  }
  .nav-toggle {
    display: inline-flex;
    border: 1px solid var(--xjx-line);
    background: #fff;
    color: var(--xjx-ink);
    border-radius: 10px;
    padding: 6px 10px;
  }
  .content,
  .topbar {
    padding-left: 16px;
    padding-right: 16px;
  }
  .who {
    display: none;
  }
}
</style>

<style>
.menu.el-menu {
  background: transparent;
}
.menu .el-menu-item {
  color: #f6d5dc;
  border-radius: 12px;
  margin: 4px 12px;
  height: 46px;
}
.menu .el-menu-item:hover {
  background: rgba(255, 255, 255, 0.06);
  color: #fff;
}
.menu .el-menu-item.is-active {
  background: #e11d48;
  color: #fff;
}
</style>
