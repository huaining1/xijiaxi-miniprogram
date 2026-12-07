import { http } from '@/api/http'
import type { PublicConfig } from '@/api/types'

export async function fetchPublicConfig() {
  const { data } = await http.get<PublicConfig>('/api/v1/public/config')
  return data
}
