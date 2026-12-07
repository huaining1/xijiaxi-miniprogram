let messageGranted = false
let chatGranted = false

export async function ensureOfflineQuota(scene: 'message' | 'chat' | 'match') {
  if (scene === 'message' && messageGranted) return
  if (scene === 'chat' && chatGranted) return
  try {
    const { grantSubscribe } = await import('@/api')
    await grantSubscribe(1)
    if (scene === 'message') messageGranted = true
    if (scene === 'chat') chatGranted = true
  } catch (err) {
    /* 订阅额度累加失败不阻断牵线与聊天 */
  }
}
