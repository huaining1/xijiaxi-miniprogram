export function formatMoney(value: number | string | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '¥0.00'
  return `¥${num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '—'
  const hasZone = /[zZ]$|[+-]\d{2}:\d{2}$/.test(value)
  const date = new Date(hasZone ? value : `${value}Z`)
  if (Number.isNaN(date.getTime())) return value
  const text = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date)
  return text.replace(/\//g, '-')
}

export function formatRate(rate: number | null | undefined): string {
  const pct = Math.round(Number(rate ?? 0) * 10000) / 100
  if (!Number.isFinite(pct)) return '—'
  const text = pct.toFixed(2).replace(/\.00$/, '').replace(/(\.\d)0$/, '$1')
  return `${text}%`
}

export function rateToPercent(rate: number): number {
  return Math.round(Number(rate || 0) * 10000) / 100
}

export function percentToRate(percent: number): number {
  return Math.round(Number(percent) * 100) / 10000
}

export function genderLabel(gender: string): string {
  if (gender === 'male') return '男'
  if (gender === 'female') return '女'
  return gender || '—'
}

export function channelLabel(channel: string): string {
  const map: Record<string, string> = {
    wechat: '微信',
    alipay: '支付宝',
    bank: '银行卡',
    mock: '沙箱模拟',
  }
  return map[channel] || channel || '—'
}

export function planTypeLabel(planType: string): string {
  if (planType === 'vip') return 'VIP 时间卡'
  if (planType === 'match_pack') return '牵线次卡'
  return planType || '—'
}

export function providerLabel(provider: string): string {
  if (provider === 'mock') return '沙箱'
  return provider || '—'
}

export function levelLabel(level: number): string {
  const map: Record<number, string> = {
    1: 'L1 热心红娘',
    2: 'L2 线上红娘合伙人',
    3: 'L3 实体店红娘',
  }
  return map[level] || `L${level}`
}

export function phoneText(phone?: string | null): string {
  const text = phone?.trim()
  return text ? text : '未绑定'
}

export function mediaUrl(path?: string | null): string {
  const value = (path || '').trim()
  if (!value) return ''
  if (/^(https?:|data:|blob:)/i.test(value)) return value
  const base = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')
  if (value.startsWith('/')) return `${base}${value}`
  return `${base}/${value}`
}

export function asPhotoList(value: unknown): string[] {
  if (Array.isArray(value)) {
    return value.filter((item): item is string => typeof item === 'string' && item.trim().length > 0)
  }
  if (typeof value === 'string' && value.trim()) return [value.trim()]
  return []
}

export function formatProfileValue(key: string, value: unknown, age?: number | null): string {
  if (value === null || value === undefined || value === '') return '—'
  if (key === 'gender') return genderLabel(String(value))
  if (key === 'birth_year') {
    const year = Number(value)
    if (!Number.isFinite(year)) return String(value)
    if (typeof age === 'number') return `${year}（${age} 岁）`
    return `${year}（约 ${new Date().getFullYear() - year} 岁）`
  }
  if (key === 'height_cm' || key === 'pref_height_min') return `${value} cm`
  if (key === 'pref_age_min' || key === 'pref_age_max') return `${value} 岁`
  if (Array.isArray(value)) return value.length ? value.join('、') : '—'
  return String(value)
}

export function tierRange(minAmount: number, maxAmount: number | null): string {
  if (maxAmount === null || maxAmount === undefined) return `${formatMoney(minAmount)} 及以上`
  return `${formatMoney(minAmount)} – ${formatMoney(maxAmount)}`
}

export function previousYearMonth(base = new Date()): string {
  const date = new Date(base.getFullYear(), base.getMonth() - 1, 1)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`
}

export function safeInternalPath(value: unknown): string {
  if (typeof value !== 'string') return '/dashboard'
  if (!value.startsWith('/') || value.startsWith('//') || value.startsWith('/login')) return '/dashboard'
  return value
}

export async function copyText(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text)
    return
  }
  const input = document.createElement('textarea')
  input.value = text
  input.style.position = 'fixed'
  input.style.left = '-9999px'
  document.body.appendChild(input)
  input.select()
  const ok = document.execCommand('copy')
  document.body.removeChild(input)
  if (!ok) throw new Error('复制失败')
}
