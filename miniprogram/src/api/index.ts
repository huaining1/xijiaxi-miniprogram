import type {
  ChatMessage,
  CommissionItem,
  CommissionSummary,
  Conversation,
  CreatedOrder,
  Invitee,
  MatchItem,
  MatchmakerMe,
  MessageSummary,
  NoticeItem,
  PageResult,
  PayResult,
  Profile,
  PromoPreview,
  PromoTools,
  PublicConfig,
  QuotaSnapshot,
  RealnameStatus,
  StoreOrder,
  StorePlan,
  TokenResult,
  WithdrawalItem,
} from '@/types/models'
import { request } from '@/utils/request'

function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const parts: string[] = []
  Object.keys(params).forEach((key) => {
    const value = params[key]
    if (value === undefined || value === null || value === '') return
    parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
  })
  return parts.length ? `?${parts.join('&')}` : ''
}

export function getPublicConfig() {
  return request<PublicConfig>({ url: '/api/v1/public/config', auth: 'none', toast: false })
}

export function getPromoPreview(inviteCode: string) {
  return request<PromoPreview>({
    url: `/api/v1/public/promo-preview${query({ invite_code: inviteCode })}`,
    auth: 'none',
    toast: false,
  })
}

export function register(data: Record<string, unknown>) {
  return request<TokenResult>({ url: '/api/v1/auth/register', method: 'POST', data, auth: 'none' })
}

export function login(data: Record<string, unknown>) {
  return request<TokenResult>({ url: '/api/v1/auth/login', method: 'POST', data, auth: 'none' })
}

export function wxLogin(data: Record<string, unknown>) {
  return request<TokenResult>({ url: '/api/v1/auth/wx-login', method: 'POST', data, auth: 'none' })
}

export function deactivate() {
  return request<{ status: string; message: string }>({ url: '/api/v1/auth/deactivate', method: 'POST' })
}

export function getMe() {
  return request<Profile>({ url: '/api/v1/auth/me' })
}

export function getMyProfile() {
  return request<Profile>({ url: '/api/v1/profile/me' })
}

export function updateMyProfile(data: Record<string, unknown>) {
  return request<Profile>({ url: '/api/v1/profile/me', method: 'PUT', data })
}

export function getUserProfile(userId: number) {
  return request<Profile>({ url: `/api/v1/users/${userId}/profile` })
}

export function submitRealname(data: { real_name: string; id_card: string; private_image_path: string }) {
  return request<RealnameStatus>({ url: '/api/v1/verification/realname', method: 'POST', data })
}

export function getRealname() {
  return request<RealnameStatus>({ url: '/api/v1/verification/realname' })
}

export function recommend(page = 1, pageSize = 10) {
  return request<PageResult<Profile>>({
    url: `/api/v1/discovery/recommend${query({ page, page_size: pageSize })}`,
    auth: 'optional',
    toast: false,
  })
}

export function filterUsers(params: Record<string, string | number | boolean | undefined>) {
  return request<PageResult<Profile>>({ url: `/api/v1/discovery/filter${query(params)}` })
}

export function getQuota() {
  return request<QuotaSnapshot>({ url: '/api/v1/matches/quota', toast: false })
}

export function createMatch(data: { to_user_id: number; greeting: string }) {
  return request<{
    id: number
    to_user_id: number
    status: string
    greeting: string
    conversation_id: number
    conversation_status: string
    initiator_msg_count: number
    message_id: number
  }>({ url: '/api/v1/matches/request', method: 'POST', data, toast: false })
}

export function matchesReceived() {
  return request<{ items: MatchItem[] }>({ url: '/api/v1/matches/received' })
}

export function matchesSent() {
  return request<{ items: MatchItem[] }>({ url: '/api/v1/matches/sent' })
}

export function respondMatch(matchId: number, action: 'accept' | 'reject') {
  return request<{ id: number; status: string; conversation_id: number | null; conversation_status: string | null }>({
    url: `/api/v1/matches/${matchId}/respond`,
    method: 'POST',
    data: { action },
  })
}

export function conversations() {
  return request<{ items: Conversation[] }>({ url: '/api/v1/chat/conversations', toast: false })
}

export function messages(conversationId: number, afterId = 0) {
  return request<{ conversation_status: string; items: ChatMessage[] }>({
    url: `/api/v1/chat/conversations/${conversationId}/messages${query({ after_id: afterId, limit: 50 })}`,
    toast: false,
  })
}

export function postMessage(conversationId: number, data: { msg_type: 'text' | 'image'; content: string }) {
  return request<ChatMessage>({
    url: `/api/v1/chat/conversations/${conversationId}/messages`,
    method: 'POST',
    data,
    toast: false,
  })
}

export function markRead(conversationId: number) {
  return request<{ marked_count: number }>({
    url: `/api/v1/chat/conversations/${conversationId}/read`,
    method: 'POST',
    toast: false,
  })
}

export function notifications() {
  return request<{ items: NoticeItem[] }>({ url: '/api/v1/notifications' })
}

export function readAllNotifications() {
  return request<{ marked_count: number }>({ url: '/api/v1/notifications/read-all', method: 'POST' })
}

export function grantSubscribe(count = 1) {
  return request<{ template_type: string; remaining_count: number }>({
    url: '/api/v1/notifications/subscribe-quota',
    method: 'POST',
    data: { template_type: 'offline_remind', count },
    toast: false,
  })
}

export function messageSummary() {
  return request<MessageSummary>({
    url: '/api/v1/messages/summary',
    toast: false,
    redirectOnAuth: false,
  })
}

export function follow(userId: number) {
  return request<{ status: string }>({ url: `/api/v1/relations/follow/${userId}`, method: 'POST' })
}

export function unfollow(userId: number) {
  return request<{ status: string }>({ url: `/api/v1/relations/follow/${userId}`, method: 'DELETE' })
}

export function following() {
  return request<{ items: Profile[] }>({ url: '/api/v1/relations/following' })
}

export function block(userId: number) {
  return request<{ status: string }>({ url: `/api/v1/relations/block/${userId}`, method: 'POST' })
}

export function unblock(userId: number) {
  return request<{ status: string }>({ url: `/api/v1/relations/block/${userId}`, method: 'DELETE' })
}

export function blocked() {
  return request<{ items: Profile[] }>({ url: '/api/v1/relations/blocked' })
}

export function reportUser(data: { target_user_id: number; reason: string; detail: string; evidence_urls?: string[] }) {
  return request<{ id: number; status: string; message: string }>({
    url: '/api/v1/reports',
    method: 'POST',
    data: { evidence_urls: [], ...data },
  })
}

export function storePlans() {
  return request<{ items: StorePlan[] }>({ url: '/api/v1/store/plans', auth: 'none' })
}

export function createOrder(planId: number, payChannel: 'mock' | 'wechat') {
  return request<CreatedOrder>({
    url: '/api/v1/store/orders',
    method: 'POST',
    data: { plan_id: planId, pay_channel: payChannel },
  })
}

export function mockPay(orderNo: string) {
  return request<PayResult>({ url: `/api/v1/store/orders/${orderNo}/mock-pay`, method: 'POST' })
}

export function storeOrders() {
  return request<{ items: StoreOrder[] }>({ url: '/api/v1/store/orders' })
}

export function matchmakerMe() {
  return request<MatchmakerMe>({ url: '/api/v1/matchmaker/me' })
}

export function applyMatchmaker(data: { real_name: string; wechat_id: string; city: string; intro: string }) {
  return request<MatchmakerMe>({ url: '/api/v1/matchmaker/apply', method: 'POST', data })
}

export function promoTools() {
  return request<PromoTools>({ url: '/api/v1/matchmaker/promo' })
}

export function bindInvite(data: { invite_code: string; channel: 'link' | 'qrcode' | 'poster' | 'h5' }) {
  return request<{ bound: boolean; inviter_matchmaker_id: number | null; channel: string; expire_at: string | null }>({
    url: '/api/v1/matchmaker/bind-invite',
    method: 'POST',
    data,
  })
}

export function invitees() {
  return request<{ total: number; items: Invitee[] }>({ url: '/api/v1/matchmaker/invitees' })
}

export function commissions() {
  return request<{ summary: CommissionSummary; items: CommissionItem[] }>({ url: '/api/v1/matchmaker/commissions' })
}

export function createWithdrawal(data: { amount: number; channel: 'wechat' | 'alipay'; account_info: string; receive_qr_url: string }) {
  return request<WithdrawalItem>({ url: '/api/v1/matchmaker/withdrawals', method: 'POST', data })
}

export function withdrawals() {
  return request<{ items: WithdrawalItem[] }>({ url: '/api/v1/matchmaker/withdrawals' })
}
