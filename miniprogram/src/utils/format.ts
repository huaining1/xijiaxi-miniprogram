export function money(value?: number | string | null): string {
  const num = Number(value || 0)
  if (!Number.isFinite(num)) return '0.00'
  return num.toFixed(2)
}

export function ratePercent(rate?: number | string | null): string {
  const num = Number(rate || 0)
  if (!Number.isFinite(num)) return '0%'
  return `${Math.round(num * 100)}%`
}

function pad(n: number): string {
  return n < 10 ? `0${n}` : String(n)
}

export function formatTime(iso?: string | null): string {
  if (!iso) return ''
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return String(iso).replace('T', ' ').slice(0, 16)
  const now = new Date()
  const hm = `${pad(date.getHours())}:${pad(date.getMinutes())}`
  if (date.toDateString() === now.toDateString()) return hm
  return `${date.getMonth() + 1}/${date.getDate()} ${hm}`
}

export function formatDate(iso?: string | null): string {
  if (!iso) return ''
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return String(iso).slice(0, 10)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function genderText(gender?: string): string {
  if (gender === 'male') return '男'
  if (gender === 'female') return '女'
  return ''
}

export function vipText(level?: number): string {
  if ((level || 0) >= 2) return 'SVIP'
  if ((level || 0) >= 1) return 'VIP'
  return ''
}

export function auditText(status?: string): string {
  if (status === 'approved') return '已通过'
  if (status === 'pending') return '审核中'
  if (status === 'rejected') return '未通过'
  return '未提交'
}

export function profileMeta(item: { age?: number | null; height_cm?: number | null; education?: string }): string {
  const parts: string[] = []
  if (item.age) parts.push(`${item.age}岁`)
  if (item.height_cm) parts.push(`${item.height_cm}cm`)
  if (item.education) parts.push(item.education)
  return parts.join(' · ')
}

export function channelLabel(channel?: string): string {
  const map: Record<string, string> = {
    wechat: '微信',
    alipay: '支付宝',
    bank: '银行卡',
    mock: '模拟支付',
    h5: 'H5',
    qrcode: '小程序码',
    poster: '海报',
    link: '链接',
  }
  return map[channel || ''] || channel || ''
}

export function orderStatusText(status?: string): string {
  const map: Record<string, string> = {
    pending: '待支付',
    paid: '已支付',
    refunded: '已退款',
    closed: '已关闭',
  }
  return map[status || ''] || status || ''
}

export function matchStatusText(status?: string): string {
  const map: Record<string, string> = {
    none: '未牵线',
    pending: '待回应',
    accepted: '已同意',
    rejected: '已拒绝',
  }
  return map[status || ''] || status || ''
}

export function ledgerStatusText(status?: string): string {
  const map: Record<string, string> = {
    frozen: '冻结中',
    available: '已结算',
    withdrawn: '已提现',
    reversed: '已撤销',
  }
  return map[status || ''] || status || ''
}

export function withdrawStatusText(status?: string): string {
  const map: Record<string, string> = {
    pending: '审核中',
    approved: '待打款',
    paid: '已打款',
    rejected: '已驳回',
  }
  return map[status || ''] || status || ''
}

export function noticeCategory(category?: string): string {
  const map: Record<string, string> = {
    match: '牵线',
    audit: '审核',
    commission: '收益',
    system: '系统',
  }
  return map[category || ''] || '通知'
}

export function protectText(status?: string): string {
  if (status === 'active') return '保护期内'
  if (status === 'expired') return '已到期'
  return status || ''
}

export function initialOf(name?: string): string {
  const text = (name || '喜').trim()
  return text ? text.slice(0, 1) : '喜'
}
