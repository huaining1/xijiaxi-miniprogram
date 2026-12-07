export interface Profile {
  user_id: number
  nickname: string
  gender: string
  birth_year?: number | null
  age?: number | null
  height_cm?: number | null
  city?: string
  district?: string
  education?: string
  occupation?: string
  income_range?: string
  marital_status?: string
  housing_status?: string
  car_status?: string
  bio?: string
  avatar_url?: string
  photos?: string[]
  pref_age_min?: number
  pref_age_max?: number
  pref_height_min?: number
  pref_city?: string
  pref_education?: string
  pref_desc?: string
  profile_audit_status?: string
  profile_audit_remark?: string
  is_realname_verified?: boolean
  completeness_score?: number
  is_vip?: boolean
  vip_level?: number
  vip_expire_at?: string | null
  last_active_at?: string | null
  vip_locked_fields?: string[]
  match_score?: number
  match_reasons?: string[]
  is_following?: boolean
  match_status?: string
  phone?: string
  has_pending_edit?: boolean
  pending_profile?: Record<string, unknown> | null
  bonus_match_quota?: number
  role?: string
  status?: string
  matchmaker?: {
    id: number
    status: string
    level: number
    invite_code: string
    commission_rate: number
  } | null
  bound_inviter_matchmaker_id?: number | null
  invite_expire_at?: string | null
}

export interface PublicConfig {
  app_name: string
  audit_mode: boolean
  mock_external_services: boolean
  min_withdrawal_amount: string
  invite_protect_days: number
  commission_freeze_days: number
  user_service_agreement: string
  privacy_policy: string
}

export interface TokenResult {
  access_token: string
  token_type: string
  user_id: number
  role: string
  is_new_user: boolean
}

export interface PageResult<T> {
  total: number
  page: number
  page_size: number
  guest?: boolean
  items: T[]
}

export interface QuotaPack {
  id: number
  order_no: string
  total_count: number
  remaining_count: number
  expire_at: string
  status: string
}

export interface QuotaSnapshot {
  daily_limit: number
  daily_used: number
  daily_remaining: number
  bonus_remaining: number
  pack_remaining: number
  total_remaining: number
  next_consume_source: string
  is_vip: boolean
  vip_level: number
  packs: QuotaPack[]
}

export interface Conversation {
  id: number
  peer_user_id: number
  peer: Profile | null
  status: string
  initiator_id: number | null
  initiator_msg_count: number
  last_message_preview: string
  last_message_at: string
  unread_count: number
}

export interface ChatMessage {
  id: number
  conversation_id: number
  sender_id: number
  receiver_id: number
  msg_type: string
  content: string
  is_read: boolean
  created_at: string
  client_msg_id?: string
  pending?: boolean
}

export interface MatchItem {
  id: number
  from_user_id: number
  to_user_id: number
  greeting: string
  status: string
  created_at: string
  handled_at: string | null
  conversation_id: number | null
  conversation_status: string | null
  peer: Profile | null
}

export interface NoticeItem {
  id: number
  category: string
  title: string
  content: string
  related_id: number | null
  is_read: boolean
  created_at: string
}

export interface MessageSummary {
  unread_chats: number
  pending_matches: number
  unread_notifications: number
  total_badge: number
}

export interface StorePlan {
  id: number
  code: string
  name: string
  plan_type: 'vip' | 'match_pack' | string
  vip_level: number
  duration_days: number
  price: number
  original_price: number
  daily_match_limit: number
  pack_count: number
  benefits: string[]
  is_active: boolean
  sort_order: number
}

export interface StoreOrder {
  order_no: string
  plan_name: string
  plan_code?: string
  order_type: string
  amount: number
  pay_channel: string
  status: string
  paid_at: string | null
  refunded_at?: string | null
  created_at: string
}

export interface CreatedOrder {
  order_no: string
  plan_name: string
  plan_code: string
  order_type: string
  amount: number
  status: string
  mock_pay_enabled: boolean
}

export interface PayResult {
  order_no: string
  status: string
  order_type: string
  amount: number
  paid_at: string | null
  commission_generated: boolean
  commission_amount: number
  vip_expire_at: string | null
  pack_remaining: number | null
}

export interface RealnameStatus {
  status: string
  id?: number
  real_name?: string
  id_card_masked?: string
  remark?: string
  has_image?: boolean
  created_at?: string
  private_image_path?: string
}

export interface CommissionSummary {
  total_earned: number
  frozen_amount: number
  withdrawable_amount: number
  withdrawing_amount: number
  withdrawn_amount: number
}

export interface MatchmakerMe {
  applied: boolean
  status: string
  id?: number
  level?: number
  level_name?: string
  commission_rate?: number
  invite_code?: string
  real_name?: string
  wechat_id?: string
  city?: string
  intro?: string
  audit_remark?: string
  invitee_count?: number
  summary?: CommissionSummary | null
  approved_at?: string | null
  current_month?: string
  current_month_sales?: number
  current_sales_tier_code?: string | null
  next_tier_code?: string | null
  next_tier_target_amount?: number
  next_tier_rate?: number | null
  progress_percent?: number
  reached_top_tier?: boolean
}

export interface PromoTools {
  invite_code: string
  level_name: string
  commission_rate_percent: number
  promo_link: string
  h5_link: string
  url_link: string
  miniprogram_path: string
  qrcode_data_url: string
}

export interface PromoPreview {
  invite_code: string
  h5_link: string
  url_link: string
  miniprogram_path: string
  qrcode_data_url: string
  matchmaker: {
    id: number
    real_name: string
    city: string
    intro: string
    wechat_id: string
    level: number
    level_name: string
    invite_code: string
  }
  guests: Profile[]
}

export interface Invitee {
  user_id: number
  nickname: string
  gender: string
  city: string
  is_realname_verified: boolean
  is_vip: boolean
  channel: string
  status: string
  protect_status: string
  bound_at: string
  expire_at: string | null
}

export interface CommissionItem {
  id: number
  order_no: string
  order_type: string
  buyer_user_id: number
  order_amount: number
  commission_rate: number
  commission_amount: number
  level_type: string
  status: string
  freeze_until: string
  settled_at: string | null
  created_at: string
}

export interface WithdrawalItem {
  id: number
  withdraw_no: string
  amount: number
  channel: string
  account_info: string
  receive_qr_url: string
  payout_proof_url: string
  status: string
  audit_remark: string
  paid_at: string | null
  created_at: string
}

export interface BadgeState {
  unread_chats: number
  pending_matches: number
  unread_notifications: number
  total_badge: number
}
