const CHANNELS = ['link', 'qrcode', 'poster', 'h5']
const INVITE_KEY = 'xx_invite_code'
const CHANNEL_KEY = 'xx_invite_channel'

export type InviteChannel = 'link' | 'qrcode' | 'poster' | 'h5'

export function readUrlParam(key: string): string {
  if (typeof window === 'undefined' || !window.location) return ''
  const hash = window.location.hash || ''
  const search = window.location.search || ''
  const hashQuery = hash.indexOf('?') >= 0 ? hash.slice(hash.indexOf('?')) : ''
  const bags = [search, hashQuery]
  for (let i = 0; i < bags.length; i += 1) {
    const raw = bags[i].charAt(0) === '?' ? bags[i].slice(1) : bags[i]
    if (!raw) continue
    const parts = raw.split('&')
    for (let j = 0; j < parts.length; j += 1) {
      const eq = parts[j].indexOf('=')
      const name = decodeURIComponent(eq >= 0 ? parts[j].slice(0, eq) : parts[j])
      if (name === key) {
        return decodeURIComponent(eq >= 0 ? parts[j].slice(eq + 1) : '')
      }
    }
  }
  return ''
}

export function captureInvite(query?: Record<string, string | undefined>) {
  const code = String((query && query.invite_code) || readUrlParam('invite_code') || '').trim()
  const channel = String((query && query.channel) || readUrlParam('channel') || '').trim()
  if (code) uni.setStorageSync(INVITE_KEY, code)
  if (CHANNELS.indexOf(channel) >= 0) uni.setStorageSync(CHANNEL_KEY, channel)
}

export function storedInvite(): { invite_code: string; channel: InviteChannel } {
  const inviteCode = String(uni.getStorageSync(INVITE_KEY) || '')
  const raw = String(uni.getStorageSync(CHANNEL_KEY) || 'link')
  const channel = (CHANNELS.indexOf(raw) >= 0 ? raw : 'link') as InviteChannel
  return { invite_code: inviteCode, channel }
}
