import { reactive } from 'vue'
import { fetchDashboard } from '@/api/admin'
import { readErrorMessage } from '@/api/http'
import type { DashboardData } from '@/api/types'

interface BadgeState extends DashboardData {
  ready: boolean
  loading: boolean
  error: string
}

export const badgeState = reactive<BadgeState>({
  ready: false,
  loading: false,
  error: '',
  total_users: 0,
  online_ws_users: 0,
  pending_profiles: 0,
  pending_realnames: 0,
  pending_matchmakers: 0,
  approved_matchmakers: 0,
  total_vip_revenue: 0,
  total_pack_revenue: 0,
  total_revenue: 0,
  total_commission: 0,
  pending_withdrawals: 0,
  pending_reports: 0,
})

let requestSeq = 0

export async function refreshBadges() {
  const current = ++requestSeq
  if (!badgeState.ready) badgeState.loading = true
  try {
    const data = await fetchDashboard()
    if (current !== requestSeq) return data
    Object.assign(badgeState, data)
    badgeState.ready = true
    badgeState.error = ''
    return data
  } catch (error) {
    if (current === requestSeq) {
      badgeState.error = readErrorMessage(error, '看板数据加载失败') || '看板数据加载失败'
    }
    throw error
  } finally {
    if (current === requestSeq) badgeState.loading = false
  }
}
