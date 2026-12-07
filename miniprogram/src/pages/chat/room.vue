<template>
  <view class="room">
    <view v-if="banner" class="banner bar">
      <text>{{ banner }}</text>
      <button v-if="showAgree" class="btn btn-primary agree" hover-class="btn-hover" @click="acceptMatch">同意牵线</button>
    </view>
    <scroll-view scroll-y class="msgs" :style="{ height: scrollHeight + 'px' }" :scroll-into-view="anchor">
      <view
        v-for="item in messages"
        :id="domId(item)"
        :key="item.client_msg_id || item.id"
        class="line"
        :class="{ mine: item.sender_id === myId }"
      >
        <view class="bubble" @longpress="copyMessage(item)">
          <image
            v-if="item.msg_type === 'image'"
            class="pic"
            :src="imageUrl(item.content)"
            mode="widthFix"
            @click="preview(item.content)"
          />
          <text v-else class="text">{{ item.content }}</text>
        </view>
        <text v-if="item.sender_id === myId" class="receipt">{{ item.pending ? '发送中' : item.is_read ? '已读' : '未读' }}</text>
      </view>
    </scroll-view>
    <view class="composer">
      <view v-if="emojiOpen" class="emojis">
        <text v-for="emoji in emojis" :key="emoji" class="emoji" @click="appendEmoji(emoji)">{{ emoji }}</text>
      </view>
      <view class="row">
        <text v-if="canMedia" class="tool" @click="emojiOpen = !emojiOpen">表情</text>
        <text v-if="canMedia" class="tool" @click="pickImage">图片</text>
        <input
          v-model="text"
          class="input composer-input"
          :disabled="inputLocked"
          :placeholder="placeholder"
          placeholder-class="ph"
          confirm-type="send"
          cursor-spacing="24"
          @confirm="sendText"
        />
        <button class="btn btn-primary send" hover-class="btn-hover" :disabled="inputLocked || !text.trim() || sending" @click="sendText">
          发送
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { onLoad, onReady, onShow, onUnload } from '@dcloudio/uni-app'
import { conversations, markRead, matchesReceived, messages as fetchMessages, postMessage, respondMatch } from '@/api'
import { EMOJIS } from '@/constants/options'
import { useAppStore } from '@/stores/app'
import type { ChatMessage, Profile } from '@/types/models'
import { mediaUrl } from '@/utils/env'
import { copyText, notify } from '@/utils/feedback'
import { requireLogin } from '@/utils/nav'
import { uploadPublicImage } from '@/utils/request'
import { ensureOfflineQuota } from '@/utils/subscribe'
import { chatSocket, type WsPacket } from '@/utils/ws'

const store = useAppStore()
const emojis = EMOJIS
const convId = ref(0)
const messages = ref<ChatMessage[]>([])
const status = ref('pending_reply')
const initiatorId = ref(0)
const ice = ref(0)
const peer = ref<Profile | null>(null)
const matchId = ref(0)
const text = ref('')
const sending = ref(false)
const emojiOpen = ref(false)
const anchor = ref('')
const scrollHeight = ref(480)
const quotaOnce = ref(false)
const waiters = new Map<string, (ok: boolean, detail?: string) => void>()
let offs: Array<() => void> = []

const myId = computed(() => store.userId)
const iAmInitiator = computed(() => initiatorId.value === myId.value && initiatorId.value > 0)
const eligible = computed(() => {
  const me = store.user
  if (!me) return true
  return me.profile_audit_status === 'approved' && !!me.is_realname_verified
})
const showAgree = computed(() => status.value === 'pending_reply' && !iAmInitiator.value && !!matchId.value)
const inputLocked = computed(() => {
  if (!eligible.value) return true
  if (status.value === 'rejected' || status.value === 'blocked') return true
  return status.value === 'pending_reply' && iAmInitiator.value && ice.value >= 2
})
const canMedia = computed(() => status.value === 'active' && !inputLocked.value)
const banner = computed(() => {
  if (!eligible.value) return '请先完成资料审核与实名认证，才能继续聊天'
  if (status.value === 'rejected') return '对方已拒绝牵线，无法继续发送消息'
  if (status.value === 'blocked') return '已拉黑，无法发送消息'
  if (status.value === 'pending_reply' && iAmInitiator.value) {
    return `已发送 ${ice.value}/2 条破冰消息，对方回复或同意后即可免费畅聊`
  }
  if (status.value === 'pending_reply' && !iAmInitiator.value) return '对方想认识你。同意牵线，或直接回复即可解锁畅聊'
  return ''
})
const placeholder = computed(() => {
  if (inputLocked.value && iAmInitiator.value && ice.value >= 2) return '已达 2 条上限，等待对方回复'
  if (status.value === 'pending_reply' && !iAmInitiator.value) return '回复后即可免费畅聊'
  if (inputLocked.value) return '当前无法发送'
  return '说点什么'
})

function domId(item: ChatMessage) {
  return `m${item.client_msg_id || item.id}`
}
function imageUrl(content: string) {
  return mediaUrl(content)
}
function preview(content: string) {
  uni.previewImage({ urls: [mediaUrl(content)], current: mediaUrl(content) })
}
function copyMessage(item: ChatMessage) {
  if (item.msg_type === 'text') copyText(item.content)
}
function maxServerId() {
  let max = 0
  messages.value.forEach((item) => {
    if (item.id > max) max = item.id
  })
  return max
}
function stick() {
  const last = messages.value[messages.value.length - 1]
  if (!last) return
  anchor.value = ''
  setTimeout(() => {
    anchor.value = domId(last)
  }, 30)
}
function measure() {
  const sys = uni.getSystemInfoSync()
  const inset = (sys.safeAreaInsets && sys.safeAreaInsets.bottom) || 0
  let extra = uni.upx2px(124) + inset
  if (banner.value) extra += uni.upx2px(showAgree.value ? 150 : 96)
  if (emojiOpen.value) extra += uni.upx2px(210)
  scrollHeight.value = Math.max(180, sys.windowHeight - extra)
}
function sortMessages() {
  messages.value.sort((a, b) => {
    const ai = a.id > 0 ? a.id : Number.MAX_SAFE_INTEGER
    const bi = b.id > 0 ? b.id : Number.MAX_SAFE_INTEGER
    return ai - bi
  })
}
function upsert(item: ChatMessage) {
  const index = messages.value.findIndex(
    (row) => row.id === item.id || (!!item.client_msg_id && row.client_msg_id === item.client_msg_id),
  )
  if (index >= 0) messages.value[index] = { ...messages.value[index], ...item, pending: false }
  else messages.value.push({ ...item, pending: false })
  sortMessages()
}
function removeLocal(localId: string) {
  messages.value = messages.value.filter((item) => item.client_msg_id !== localId)
}

async function refreshMeta() {
  const list = await conversations()
  const conv = (list.items || []).find((item) => item.id === convId.value)
  if (!conv) return
  status.value = conv.status
  initiatorId.value = conv.initiator_id || 0
  ice.value = conv.initiator_msg_count || 0
  peer.value = conv.peer
  uni.setNavigationBarTitle({ title: (conv.peer && conv.peer.nickname) || '聊天' })
  if (status.value === 'pending_reply' && initiatorId.value !== myId.value) {
    const received = await matchesReceived()
    const hit = (received.items || []).find((item) => item.conversation_id === convId.value && item.status === 'pending')
    matchId.value = hit ? hit.id : 0
  } else {
    matchId.value = 0
  }
}

async function syncAfter(afterId?: number) {
  const after = afterId === undefined ? maxServerId() : afterId
  const result = await fetchMessages(convId.value, after)
  if (result.conversation_status) status.value = result.conversation_status
  ;(result.items || []).forEach((item) => upsert(item))
  stick()
}

async function markConversationRead() {
  try {
    await markRead(convId.value)
  } catch (err) {
    /* 已读失败不打断聊天 */
  }
  chatSocket.send({ type: 'mark_read', conversation_id: convId.value })
}

function waitFor(localId: string) {
  return new Promise<{ ok: boolean; detail?: string }>((resolve) => {
    const timer = setTimeout(() => {
      waiters.delete(localId)
      resolve({ ok: false })
    }, 8000)
    waiters.set(localId, (ok, detail) => {
      clearTimeout(timer)
      waiters.delete(localId)
      resolve({ ok, detail })
    })
  })
}

function onNewMessage(packet: WsPacket) {
  const data = (packet.data || {}) as ChatMessage
  if (Number(data.conversation_id) !== convId.value) return
  upsert(data)
  if (data.client_msg_id && waiters.has(data.client_msg_id)) {
    const done = waiters.get(data.client_msg_id)
    if (done) done(true)
  }
  if (data.sender_id !== myId.value) markConversationRead()
  if (status.value === 'pending_reply') refreshMeta()
  stick()
}

function onRead(packet: WsPacket) {
  const data = packet.data || {}
  if (Number(data.conversation_id) !== convId.value) return
  if (Number(data.reader_id) === myId.value) return
  messages.value.forEach((item) => {
    if (item.sender_id === myId.value) item.is_read = true
  })
}

function onError(packet: WsPacket) {
  const data = packet.data || {}
  const localId = data.client_msg_id ? String(data.client_msg_id) : ''
  if (localId && waiters.has(localId)) {
    const done = waiters.get(localId)
    if (done) done(false, String(data.detail || '发送失败'))
    return
  }
  if (data.detail) notify(String(data.detail))
}

async function deliver(msgType: 'text' | 'image', content: string) {
  if (sending.value || inputLocked.value) return
  const localId = `c${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
  sending.value = true
  messages.value.push({
    id: -Date.now(),
    conversation_id: convId.value,
    sender_id: myId.value,
    receiver_id: peer.value ? peer.value.user_id : 0,
    msg_type: msgType,
    content,
    is_read: false,
    created_at: new Date().toISOString(),
    client_msg_id: localId,
    pending: true,
  })
  stick()
  try {
    if (!quotaOnce.value) {
      quotaOnce.value = true
      ensureOfflineQuota('chat')
    }
    if (chatSocket.isOpen()) {
      chatSocket.send({
        type: 'send_message',
        client_msg_id: localId,
        conversation_id: convId.value,
        msg_type: msgType,
        content,
      })
      const result = await waitFor(localId)
      if (!result.ok) {
        await syncAfter()
        const landed = messages.value.some((item) => item.client_msg_id === localId && item.id > 0)
        if (!landed) throw new Error(result.detail || '发送超时，请重试')
      }
    } else {
      const saved = await postMessage(convId.value, { msg_type: msgType, content })
      upsert({ ...saved, client_msg_id: localId })
    }
    await refreshMeta()
  } catch (err: any) {
    removeLocal(localId)
    notify((err && err.message) || '发送失败')
  } finally {
    sending.value = false
    stick()
  }
}

function sendText() {
  const content = text.value.trim()
  if (!content || inputLocked.value || sending.value) return
  text.value = ''
  emojiOpen.value = false
  deliver('text', content)
}

function appendEmoji(emoji: string) {
  if (inputLocked.value) return
  text.value += emoji
}

async function pickImage() {
  if (!canMedia.value) return
  const chosen: any = await new Promise((resolve, reject) => {
    uni.chooseImage({
      count: 1,
      sizeType: ['compressed'],
      success: resolve,
      fail: reject,
    })
  }).catch(() => null)
  const path = chosen && chosen.tempFilePaths && chosen.tempFilePaths[0]
  if (!path) return
  try {
    uni.showLoading({ title: '上传中', mask: true })
    const uploaded = await uploadPublicImage(path, 'chat')
    uni.hideLoading()
    await deliver('image', uploaded.url)
  } catch (err) {
    uni.hideLoading()
  }
}

async function acceptMatch() {
  if (!matchId.value) {
    notify('未找到待处理的牵线')
    return
  }
  try {
    await respondMatch(matchId.value, 'accept')
    await refreshMeta()
    await syncAfter(0)
    notify('已同意牵线，可以免费畅聊了')
  } catch (err) {
    /* 请求层提示 */
  }
}

async function bootstrap() {
  chatSocket.connect()
  await Promise.all([syncAfter(0), refreshMeta()])
  await markConversationRead()
  measure()
  stick()
}

watch([banner, emojiOpen, showAgree], () => measure())

onLoad((query) => {
  convId.value = Number((query && query.id) || 0)
  if (!requireLogin(`/pages/chat/room?id=${convId.value}`)) return
  if (!convId.value) {
    notify('会话不存在')
    uni.navigateBack()
    return
  }
  if (!store.user) store.refreshMe()
  offs = [
    chatSocket.on('new_message', onNewMessage),
    chatSocket.on('read_receipt', onRead),
    chatSocket.on('error', onError),
    chatSocket.on('reconnected', () => {
      syncAfter().then(() => refreshMeta())
    }),
  ]
  bootstrap()
})

onReady(() => measure())
onShow(() => {
  if (convId.value && messages.value.length) syncAfter()
  measure()
})
onUnload(() => {
  offs.forEach((off) => off())
  offs = []
})
</script>

<style scoped>
.room {
  background: #fff7f5;
}

.bar {
  margin: 0;
  border-radius: 0;
}

.agree {
  height: 64rpx;
  margin-top: 12rpx;
  font-size: 26rpx;
}

.msgs {
  padding: 20rpx 24rpx;
}

.line {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  margin-bottom: 18rpx;
}

.line.mine {
  align-items: flex-end;
}

.bubble {
  max-width: 78%;
  padding: 18rpx 22rpx;
  border-radius: 24rpx;
  background: #fff;
  box-shadow: 0 8rpx 20rpx rgba(120, 36, 48, 0.05);
}

.mine .bubble {
  color: #fff;
  background: linear-gradient(135deg, #fb7185, #e11d48);
}

.text {
  font-size: 28rpx;
  line-height: 1.6;
  white-space: pre-wrap;
}

.pic {
  width: 320rpx;
  border-radius: 16rpx;
}

.receipt {
  margin-top: 6rpx;
  color: #b7a29c;
  font-size: 20rpx;
}

.composer {
  padding: 12rpx 20rpx calc(12rpx + env(safe-area-inset-bottom));
  background: #fffdfb;
  border-top: 1rpx solid rgba(225, 29, 72, 0.08);
}

.composer-input {
  flex: 1;
  min-height: 72rpx;
  margin: 0 12rpx;
}

.send {
  width: 132rpx;
  height: 72rpx;
  font-size: 26rpx;
}

.tool {
  color: #e11d48;
  font-size: 24rpx;
  padding: 0 8rpx;
}

.emojis {
  display: flex;
  flex-wrap: wrap;
  margin-bottom: 12rpx;
}

.emoji {
  width: 72rpx;
  height: 72rpx;
  line-height: 72rpx;
  text-align: center;
  font-size: 40rpx;
}
</style>
