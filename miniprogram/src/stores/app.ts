import { defineStore } from 'pinia'
import { getMe, getPublicConfig, messageSummary } from '@/api'
import type { BadgeState, Profile, PublicConfig } from '@/types/models'
import { clearSession, getToken, getUserId, setSession } from '@/utils/storage'
import { onAuthLost } from '@/utils/request'
import { chatSocket } from '@/utils/ws'

function emptyBadges(): BadgeState {
  return { unread_chats: 0, pending_matches: 0, unread_notifications: 0, total_badge: 0 }
}

function applyTabBadge(total: number) {
  if (total > 0) {
    uni.setTabBarBadge({
      index: 1,
      text: total > 99 ? '99+' : String(total),
      fail() {},
    })
    return
  }
  uni.removeTabBarBadge({ index: 1, fail() {} })
}

export const useAppStore = defineStore('app', {
  state: () => ({
    token: getToken(),
    userId: getUserId(),
    user: null as Profile | null,
    publicConfig: null as PublicConfig | null,
    badges: emptyBadges(),
  }),
  getters: {
    isLoggedIn: (state) => !!state.token,
    auditMode: (state) => !!(state.publicConfig && state.publicConfig.audit_mode),
  },
  actions: {
    async loadConfig() {
      try {
        this.publicConfig = await getPublicConfig()
      } catch (err) {
        /* 配置失败时沿用本地默认，不阻断浏览 */
      }
    },
    async refreshMe() {
      if (!this.token) {
        this.user = null
        return
      }
      const profile = await getMe()
      this.user = profile
      this.userId = profile.user_id
      setSession(this.token, profile.user_id)
    },
    async refreshBadges() {
      if (!this.token) {
        this.badges = emptyBadges()
        applyTabBadge(0)
        return
      }
      try {
        const summary = await messageSummary()
        this.badges = summary
        applyTabBadge(summary.total_badge || 0)
      } catch (err) {
        /* 角标失败不影响主流程 */
      }
    },
    async bootstrap() {
      await this.loadConfig()
      if (!this.token) return
      try {
        await this.refreshMe()
        await this.refreshBadges()
      } catch (err) {
        /* 401 已由请求层清理登录态 */
      }
    },
    applySession(token: string, userId: number) {
      this.token = token
      this.userId = userId
      setSession(token, userId)
    },
    logout() {
      this.token = ''
      this.userId = 0
      this.user = null
      this.badges = emptyBadges()
      clearSession()
      applyTabBadge(0)
      chatSocket.disconnect()
    },
  },
})

onAuthLost(() => {
  const store = useAppStore()
  store.token = ''
  store.userId = 0
  store.user = null
  store.badges = emptyBadges()
  applyTabBadge(0)
  chatSocket.disconnect()
})
