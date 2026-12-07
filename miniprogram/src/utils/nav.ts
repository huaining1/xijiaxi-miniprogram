import { getToken } from './storage'

const TABS = [
  '/pages/discovery/index',
  '/pages/message/index',
  '/pages/matchmaker/index',
  '/pages/mine/index',
]

export function isTab(url: string): boolean {
  return TABS.indexOf(url.split('?')[0]) >= 0
}

export function goLogin(redirect?: string) {
  const url = redirect ? `/pages/auth/login?redirect=${encodeURIComponent(redirect)}` : '/pages/auth/login'
  uni.navigateTo({ url })
}

export function requireLogin(redirect: string): boolean {
  if (getToken()) return true
  uni.redirectTo({ url: `/pages/auth/login?redirect=${encodeURIComponent(redirect)}` })
  return false
}

export function finishLogin(redirect?: string, isNewUser?: boolean) {
  if (redirect && isTab(redirect)) {
    uni.switchTab({ url: redirect.split('?')[0] })
    return
  }
  if (redirect) {
    uni.redirectTo({ url: redirect.charAt(0) === '/' ? redirect : `/${redirect}` })
    return
  }
  if (isNewUser) {
    uni.redirectTo({ url: '/pages/profile/edit' })
    return
  }
  uni.switchTab({ url: '/pages/discovery/index' })
}
