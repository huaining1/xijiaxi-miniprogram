const TOKEN = 'xx_token'
const USER_ID = 'xx_user_id'

export function getToken(): string {
  return String(uni.getStorageSync(TOKEN) || '')
}

export function getUserId(): number {
  return Number(uni.getStorageSync(USER_ID) || 0)
}

export function setSession(token: string, userId: number) {
  uni.setStorageSync(TOKEN, token)
  uni.setStorageSync(USER_ID, userId)
}

export function clearSession() {
  uni.removeStorageSync(TOKEN)
  uni.removeStorageSync(USER_ID)
}
