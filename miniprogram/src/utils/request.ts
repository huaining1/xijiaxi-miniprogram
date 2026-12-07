import { apiOrigin } from './env'
import { notify } from './feedback'
import { clearSession, getToken } from './storage'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type AuthMode = 'auto' | 'none' | 'optional'

interface RequestOptions {
  url: string
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  data?: Record<string, unknown> | unknown[]
  auth?: AuthMode
  toast?: boolean
  redirectOnAuth?: boolean
}

type AuthLostHandler = () => void
let authLostHandler: AuthLostHandler | null = null
let redirecting = false

export function onAuthLost(handler: AuthLostHandler) {
  authLostHandler = handler
}

function joinUrl(path: string): string {
  if (path.indexOf('http://') === 0 || path.indexOf('https://') === 0) return path
  const origin = apiOrigin()
  const normalized = path.charAt(0) === '/' ? path : `/${path}`
  return `${origin}${normalized}`
}

function parseDetail(data: any, status: number): string {
  const detail = data && data.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const text = detail
      .map((item) => {
        if (!item) return ''
        if (typeof item === 'string') return item
        if (item.msg) return String(item.msg)
        return ''
      })
      .filter(Boolean)
      .join('；')
    if (text) return text
  }
  if (data && typeof data.message === 'string' && data.message) return data.message
  return `请求失败（${status}）`
}

function currentRoute(): string {
  const pages = getCurrentPages()
  const current = pages[pages.length - 1] as { route?: string } | undefined
  return (current && current.route) || ''
}

function redirectLogin() {
  if (redirecting) return
  const stay = [
    'pages/discovery/index',
    'pages/message/index',
    'pages/matchmaker/index',
    'pages/mine/index',
    'pages/auth/login',
    'pages/promo/h5',
  ]
  if (stay.indexOf(currentRoute()) >= 0) return
  redirecting = true
  uni.navigateTo({
    url: '/pages/auth/login',
    complete() {
      setTimeout(() => {
        redirecting = false
      }, 800)
    },
  })
}

function loseAuth() {
  if (getToken()) clearSession()
  if (authLostHandler) authLostHandler()
}

export function request<T>(options: RequestOptions): Promise<T> {
  const method = options.method || 'GET'
  const auth = options.auth || 'auto'
  const toast = options.toast !== false
  const redirectOnAuth = options.redirectOnAuth !== false
  const header: Record<string, string> = { 'Content-Type': 'application/json' }
  if (auth !== 'none' && getToken()) header.Authorization = `Bearer ${getToken()}`

  return new Promise<T>((resolve, reject) => {
    uni.request({
      url: joinUrl(options.url),
      method,
      data: method === 'GET' || method === 'DELETE' ? undefined : (options.data as any),
      header,
      timeout: 20000,
      success(res) {
        const status = res.statusCode || 0
        let body: any = res.data
        if (typeof body === 'string' && body) {
          try {
            body = JSON.parse(body)
          } catch (err) {
            body = { detail: body }
          }
        }
        if (status >= 200 && status < 300) {
          resolve(body as T)
          return
        }
        const message = parseDetail(body, status)
        if (status === 401 && auth === 'optional' && getToken()) {
          loseAuth()
          request<T>({ ...options, auth: 'none', toast: false, redirectOnAuth: false })
            .then(resolve)
            .catch(reject)
          return
        }
        if (status === 401 && auth !== 'none') {
          loseAuth()
          if (toast) notify(message || '登录已失效，请重新登录')
          if (redirectOnAuth) redirectLogin()
          reject(new ApiError(message, status))
          return
        }
        if (toast) notify(message)
        reject(new ApiError(message, status))
      },
      fail() {
        const message = '网络异常，请稍后重试'
        if (toast) notify(message)
        reject(new ApiError(message, 0))
      },
    })
  })
}

function upload<T>(url: string, filePath: string): Promise<T> {
  const header: Record<string, string> = {}
  if (getToken()) header.Authorization = `Bearer ${getToken()}`
  return new Promise<T>((resolve, reject) => {
    uni.uploadFile({
      url: joinUrl(url),
      filePath,
      name: 'file',
      header,
      timeout: 60000,
      success(res) {
        const status = res.statusCode || 0
        let body: any = {}
        try {
          body = typeof res.data === 'string' ? JSON.parse(res.data || '{}') : res.data
        } catch (err) {
          body = { detail: '上传返回无法解析' }
        }
        if (status >= 200 && status < 300) {
          resolve(body as T)
          return
        }
        const message = parseDetail(body, status)
        if (status === 401) {
          loseAuth()
          notify(message || '登录已失效，请重新登录')
          redirectLogin()
        } else {
          notify(message)
        }
        reject(new ApiError(message, status))
      },
      fail() {
        const message = '图片上传失败，请重试'
        notify(message)
        reject(new ApiError(message, 0))
      },
    })
  })
}

export function uploadPublicImage(filePath: string, subdir: 'avatars' | 'photos' | 'chat' = 'photos') {
  return upload<{ url: string }>(`/api/v1/uploads/image?subdir=${subdir}`, filePath)
}

export function uploadPrivateIdCard(filePath: string) {
  return upload<{ private_image_path: string }>('/api/v1/uploads/private-idcard', filePath)
}
