import { http } from '@/api/http'
import type {
  AdminOrder,
  CommissionTier,
  DashboardData,
  ListResponse,
  MatchmakerItem,
  PlanUpdatePayload,
  PlanWritePayload,
  ProductPlan,
  ProfileItem,
  RealnameItem,
  RecalcResult,
  RefundResult,
  ReportHandleResult,
  ReportItem,
  SystemConfigResponse,
  TokenResponse,
  WithdrawalItem,
} from '@/api/types'

export async function loginByPassword(phone: string, password: string) {
  const { data } = await http.post<TokenResponse>('/api/v1/auth/login', {
    phone,
    password,
    agreed_terms: true,
  })
  return data
}

export async function fetchDashboard() {
  const { data } = await http.get<DashboardData>('/api/admin/dashboard')
  return data
}

export async function listProfileAudits(status: string) {
  const { data } = await http.get<ListResponse<ProfileItem>>('/api/admin/audits/profiles', {
    params: { status },
  })
  return data.items
}

export async function reviewProfile(userId: number, payload: { action: 'approved' | 'rejected'; remark: string }) {
  const { data } = await http.post(`/api/admin/audits/profiles/${userId}`, payload)
  return data
}

export async function listRealnameAudits(status: string) {
  const { data } = await http.get<ListResponse<RealnameItem>>('/api/admin/audits/realnames', {
    params: { status },
  })
  return data.items
}

export async function fetchRealnameImage(recordId: number) {
  const { data } = await http.get<Blob>(`/api/admin/audits/realnames/${recordId}/image`, {
    responseType: 'blob',
  })
  return data
}

export async function deleteRealnameImage(recordId: number) {
  const { data } = await http.delete<{ id: number; deleted: boolean }>(`/api/admin/audits/realnames/${recordId}/image`)
  return data
}

export async function reviewRealname(recordId: number, payload: { action: 'approved' | 'rejected'; remark: string }) {
  const { data } = await http.post(`/api/admin/audits/realnames/${recordId}`, payload)
  return data
}

export async function listMatchmakers(status: string) {
  const { data } = await http.get<ListResponse<MatchmakerItem>>('/api/admin/matchmakers', {
    params: { status },
  })
  return data.items
}

export async function reviewMatchmaker(
  matchmakerId: number,
  payload: { action: 'approved' | 'rejected'; level: number; commission_rate: number; remark: string },
) {
  const { data } = await http.post(`/api/admin/matchmakers/${matchmakerId}/review`, payload)
  return data
}

export async function recalcMonthly(yearMonth: string) {
  const { data } = await http.post<RecalcResult>('/api/admin/matchmakers/recalc-monthly', {
    year_month: yearMonth,
  })
  return data
}

export async function listCommissionTiers() {
  const { data } = await http.get<ListResponse<CommissionTier>>('/api/admin/commission-tiers')
  return data.items
}

export async function updateCommissionTier(
  tierId: number,
  payload: { min_amount: number; max_amount: number | null; commission_rate: number },
) {
  const { data } = await http.put<CommissionTier>(`/api/admin/commission-tiers/${tierId}`, payload)
  return data
}

export async function listPlans() {
  const { data } = await http.get<ListResponse<ProductPlan>>('/api/admin/plans')
  return data.items
}

export async function createPlan(payload: PlanWritePayload) {
  const { data } = await http.post<ProductPlan>('/api/admin/plans', payload)
  return data
}

export async function updatePlan(planId: number, payload: PlanUpdatePayload) {
  const { data } = await http.put<ProductPlan>(`/api/admin/plans/${planId}`, payload)
  return data
}

export async function listOrders() {
  const { data } = await http.get<ListResponse<AdminOrder>>('/api/admin/orders')
  return data.items
}

export async function refundOrder(orderNo: string, remark: string) {
  const { data } = await http.post<RefundResult>(`/api/admin/orders/${encodeURIComponent(orderNo)}/refund`, { remark })
  return data
}

export async function settleFrozenCommissions() {
  const { data } = await http.post<{ settled_count: number }>('/api/admin/commissions/settle-all')
  return data
}

export async function listWithdrawals(status: string) {
  const { data } = await http.get<ListResponse<WithdrawalItem>>('/api/admin/withdrawals', {
    params: { status },
  })
  return data.items
}

export async function reviewWithdrawal(
  withdrawalId: number,
  payload: { action: 'approved' | 'paid' | 'rejected'; remark: string; payout_proof_url: string },
) {
  const { data } = await http.post(`/api/admin/withdrawals/${withdrawalId}/review`, payload)
  return data
}

export async function listReports(status: string) {
  const { data } = await http.get<ListResponse<ReportItem>>('/api/admin/reports', {
    params: { status },
  })
  return data.items
}

export async function handleReport(
  reportId: number,
  payload: { action: 'resolved' | 'dismissed'; ban_target_user: boolean; remark: string },
) {
  const { data } = await http.post<ReportHandleResult>(`/api/admin/reports/${reportId}/handle`, payload)
  return data
}

export async function fetchSystemConfigs() {
  const { data } = await http.get<SystemConfigResponse>('/api/admin/system-configs')
  return data
}

export async function updateSystemConfigs(configs: Record<string, string>) {
  const { data } = await http.put<{ configs: Record<string, string> }>('/api/admin/system-configs', { configs })
  return data
}
