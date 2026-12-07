export interface TokenResponse {
  access_token: string
  token_type: string
  user_id: number
  role: string
  is_new_user: boolean
}

export interface ListResponse<T> {
  items: T[]
}

export interface DashboardData {
  total_users: number
  online_ws_users: number
  pending_profiles: number
  pending_realnames: number
  pending_matchmakers: number
  approved_matchmakers: number
  total_vip_revenue: number
  total_pack_revenue: number
  total_revenue: number
  total_commission: number
  pending_withdrawals: number
  pending_reports: number
}

export interface ProfileItem {
  user_id: number
  nickname: string
  gender: string
  birth_year: number | null
  age: number | null
  height_cm: number | null
  city: string
  district: string
  education: string
  occupation: string
  income_range: string
  marital_status: string
  housing_status: string
  car_status: string
  bio: string
  avatar_url: string
  photos: string[]
  pref_age_min: number
  pref_age_max: number
  pref_height_min: number
  pref_city: string
  pref_education: string
  pref_desc: string
  profile_audit_status: string
  profile_audit_remark: string
  is_realname_verified: boolean
  is_video_ai_verified: boolean
  completeness_score: number
  is_vip: boolean
  vip_level: number
  vip_expire_at: string | null
  last_active_at: string | null
  phone: string | null
  role: string
  status: string
  bonus_match_quota: number
  agreed_terms_at: string | null
  deactivated_at: string | null
  has_pending_edit: boolean
  pending_profile: Record<string, unknown> | null
}

export interface RealnameItem {
  id: number
  user_id: number
  real_name: string
  id_card_masked: string
  private_image_path: string
  has_image: boolean
  status: string
  provider: string
  remark: string
  created_at: string
}

export interface MatchmakerItem {
  id: number
  user_id: number
  invite_code: string
  level: number
  commission_rate: number
  status: string
  real_name: string
  wechat_id: string
  city: string
  intro: string
  audit_remark: string
  invitee_count: number
  parent_matchmaker_id: number | null
  created_at: string
}

export interface RecalcItem {
  matchmaker_id: number
  valid_sales_amount: number
  achieved_rate: number
  tier_code: string
}

export interface RecalcResult {
  year_month: string
  updated_count: number
  items: RecalcItem[]
}

export interface CommissionTier {
  id: number
  tier_code: string
  min_amount: number
  max_amount: number | null
  commission_rate: number
  sort_order: number
}

export interface ProductPlan {
  id: number
  code: string
  name: string
  plan_type: string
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

export interface PlanWritePayload {
  code: string
  name: string
  plan_type: 'vip' | 'match_pack'
  price: number
  original_price: number
  duration_days: number
  vip_level: number
  daily_match_limit: number
  pack_count: number
  benefits: string[]
  is_active: boolean
  sort_order: number
}

export interface PlanUpdatePayload {
  name?: string
  price?: number
  original_price?: number
  duration_days?: number
  vip_level?: number
  daily_match_limit?: number
  pack_count?: number
  benefits?: string[]
  is_active?: boolean
  sort_order?: number
}

export interface AdminOrder {
  order_no: string
  user_id: number
  user_phone: string | null
  plan_name: string
  plan_code: string
  order_type: string
  amount: number
  pay_channel: string
  status: string
  paid_at: string | null
  refunded_at: string | null
  refund_remark: string
  created_at: string
}

export interface RefundResult {
  order_no: string
  status: string
  refunded_at: string | null
  commission_reversed_amount: number
  vip_level: number
  vip_expire_at: string | null
  pack_remaining: number | null
  operator_id: number
}

export interface WithdrawalItem {
  id: number
  withdraw_no: string
  matchmaker_id: number
  matchmaker_name: string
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

export interface ReportItem {
  id: number
  reporter_id: number
  target_user_id: number
  reason: string
  detail: string
  evidence_urls: string[]
  status: string
  handle_remark: string
  created_at: string
}

export interface ReportHandleResult {
  id: number
  status: string
  banned: boolean
}

export interface SystemConfigItem {
  key: string
  value: string
  updated_at: string | null
}

export interface SystemConfigResponse {
  configs: Record<string, string>
  items: SystemConfigItem[]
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
