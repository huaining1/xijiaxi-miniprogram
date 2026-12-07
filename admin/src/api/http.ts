import axios, { type AxiosError } from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'

const TOKEN_KEY = 'xjx_admin_token'
const SESSION_KEY = 'xjx_admin_session'

export interface AdminSession {
  token: string
  userId: number
  role: string
}

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function getSession(): AdminSession | null {
  const token = getToken()
  if (!token) return null
  const raw = localStorage.getItem(SESSION_KEY)
  if (!raw) return { token, userId: 0, role: 'admin' }
  try {
    const parsed = JSON.parse(raw) as Partial<AdminSession>
    return {
      token,
      userId: Number(parsed.userId) || 0,
      role: typeof parsed.role === 'string' ? parsed.role : 'admin',
    }
  } catch {
    return { token, userId: 0, role: 'admin' }
  }
}

export function saveSession(session: AdminSession) {
  localStorage.setItem(TOKEN_KEY, session.token)
  localStorage.setItem(SESSION_KEY, JSON.stringify({ userId: session.userId, role: session.role }))
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(SESSION_KEY)
}

function stringifyDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (!Array.isArray(detail)) return ''
  return detail
    .map((item) => {
      if (typeof item === 'string') return item
      if (!item || typeof item !== 'object' || !('msg' in item)) return ''
      const row = item as { msg?: unknown; loc?: unknown }
      const msg = typeof row.msg === 'string' ? row.msg : ''
      const loc = Array.isArray(row.loc) ? row.loc.filter((part) => part !== 'body').join('.') : ''
      return loc && msg ? `${loc}：${msg}` : msg
    })
    .filter(Boolean)
    .join('；')
}

export function readErrorMessage(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error)) {
    if (error instanceof Error && error.message) return error.message
    return fallback
  }
  if (!error.response) return '无法连接服务器，请确认接口服务已启动'
  const status = error.response.status
  const url = error.config?.url || ''
  const data = error.response.data as { detail?: unknown } | undefined
  const detailText = stringifyDetail(data?.detail)
  if ((status === 401 || status === 403) && !url.includes('/api/v1/auth/login')) return ''
  return detailText || fallback
}

export function notifyError(error: unknown, fallback: string) {
  const message = readErrorMessage(error, fallback)
  if (message) ElMessage.error(message)
}

export const http = axios.create({
  baseURL: (import.meta.env.VITE_API_BASE || '').replace(/\/$/, ''),
  timeout: 20000,
})

http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let authRedirecting = false

function handleAuthFailure(error: AxiosError<{ detail?: unknown }>) {
  const url = error.config?.url || ''
  if (url.includes('/api/v1/auth/login')) return
  clearSession()
  if (authRedirecting) return
  authRedirecting = true
  const detail = stringifyDetail(error.response?.data?.detail)
  ElMessage.error(detail || '登录已失效或没有管理员权限')
  if (router.currentRoute.value.path !== '/login') {
    const redirect = router.currentRoute.value.fullPath
    void router.replace({
      path: '/login',
      query: redirect && redirect !== '/' ? { redirect } : {},
    })
  }
  window.setTimeout(() => {
    authRedirecting = false
  }, 1200)
}

http.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ detail?: unknown }>) => {
    const status = error.response?.status
    if (status === 401 || status === 403) handleAuthFailure(error)
    return Promise.reject(error)
  },
)
