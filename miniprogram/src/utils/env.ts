function definedString(value: string | undefined): string {
  return String(value || '').trim().replace(/\/$/, '')
}

export function apiOrigin(): string {
  const fromVite = definedString(import.meta.env.VITE_API_BASE)
  if (fromVite) return fromVite
  if (typeof __XJ_API_BASE__ === 'string') {
    const fromDefine = definedString(__XJ_API_BASE__)
    if (fromDefine) return fromDefine
  }
  try {
    if (uni.getSystemInfoSync().uniPlatform === 'web') return ''
  } catch (err) {
    /* 非运行环境忽略 */
  }
  return 'http://127.0.0.1:8000'
}

export function wsOrigin(): string {
  const fromVite = definedString(import.meta.env.VITE_WS_BASE)
  if (fromVite) return fromVite
  if (typeof __XJ_WS_BASE__ === 'string') {
    const fromDefine = definedString(__XJ_WS_BASE__)
    if (fromDefine) return fromDefine
  }
  try {
    const info = uni.getSystemInfoSync()
    if (info.uniPlatform === 'web' && typeof window !== 'undefined' && window.location) {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      return `${proto}//${window.location.host}`
    }
  } catch (err) {
    /* ignore */
  }
  return 'ws://127.0.0.1:8000'
}

export function mediaUrl(path?: string | null): string {
  if (!path) return ''
  if (
    path.indexOf('data:') === 0 ||
    path.indexOf('http://') === 0 ||
    path.indexOf('https://') === 0 ||
    path.indexOf('blob:') === 0 ||
    path.indexOf('wxfile:') === 0
  ) {
    return path
  }
  const origin = apiOrigin()
  if (!origin) return path
  return origin + (path.charAt(0) === '/' ? path : `/${path}`)
}

export function isH5(): boolean {
  try {
    return uni.getSystemInfoSync().uniPlatform === 'web'
  } catch (err) {
    return false
  }
}

export function isMpWeixin(): boolean {
  try {
    return uni.getSystemInfoSync().uniPlatform === 'mp-weixin'
  } catch (err) {
    return false
  }
}
