<template>
  <view class="screen">
    <view v-if="!store.isLoggedIn" class="card">
      <EmptyState title="登录后查看消息" desc="聊天、收到的牵线和系统通知会汇总在这里" action="去登录" @action="goLogin('/pages/message/index')" />
    </view>
    <template v-else>
      <view class="seg">
        <view class="seg-item" :class="{ on: tab === 'chat' }" @click="tab = 'chat'">
          聊天<text v-if="summary.unread_chats" class="badge">{{ summary.unread_chats }}</text>
        </view>
        <view class="seg-item" :class="{ on: tab === 'match' }" @click="tab = 'match'">
          牵线<text v-if="summary.pending_matches" class="badge">{{ summary.pending_matches }}</text>
        </view>
        <view class="seg-item" :class="{ on: tab === 'notice' }" @click="tab = 'notice'">
          通知<text v-if="summary.unread_notifications" class="badge">{{ summary.unread_notifications }}</text>
        </view>
      </view>

      <view v-if="tab === 'chat'">
        <view v-if="!chats.length" class="card">
          <EmptyState title="还没有会话" desc="向喜欢的人打个招呼，对方回复后即可畅聊" />
        </view>
        <view v-for="item in chats" :key="item.id" class="card chat" @click="openChat(item.id)">
          <Avatar :src="(item.peer && item.peer.avatar_url) || ''" :name="(item.peer && item.peer.nickname) || '喜'" size="96rpx" />
          <view class="body">
            <view class="between">
              <text class="name">{{ (item.peer && item.peer.nickname) || '嘉宾' }}</text>
              <text class="muted">{{ timeText(item.last_message_at) }}</text>
            </view>
            <view class="between">
              <text class="preview">{{ item.last_message_preview || statusText(item.status) }}</text>
              <text v-if="item.unread_count" class="count">{{ item.unread_count }}</text>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="tab === 'match'">
        <view v-if="!matches.length" class="card">
          <EmptyState title="没有收到牵线" desc="有人向你打招呼时，会出现在这里" />
        </view>
        <view v-for="item in matches" :key="item.id" class="card">
          <view class="between">
            <text class="name">{{ (item.peer && item.peer.nickname) || '嘉宾' }}</text>
            <text class="tag-soft">{{ matchText(item.status) }}</text>
          </view>
          <text class="meta">{{ item.greeting }}</text>
          <text class="meta">{{ timeText(item.created_at) }}</text>
          <view v-if="item.status === 'pending'" class="actions">
            <button class="btn btn-line small" hover-class="btn-hover" @click="respond(item, 'reject')">拒绝</button>
            <button class="btn btn-primary small" hover-class="btn-hover" @click="respond(item, 'accept')">同意</button>
          </view>
          <button
            v-else-if="item.conversation_id"
            class="btn btn-ghost small-block"
            hover-class="btn-hover"
            @click="openChat(item.conversation_id)"
          >查看聊天</button>
        </view>
      </view>

      <view v-else>
        <view class="between head">
          <text class="muted">系统、审核与牵线通知</text>
          <text class="link" @click="readAll">一键已读</text>
        </view>
        <view v-if="!notices.length" class="card">
          <EmptyState title="暂无通知" desc="审核结果和牵线动态会发送到这里" />
        </view>
        <view v-for="item in notices" :key="item.id" class="card" :class="{ unread: !item.is_read }">
          <view class="between">
            <text class="tag-rose">{{ categoryText(item.category) }}</text>
            <text class="muted">{{ timeText(item.created_at) }}</text>
          </view>
          <text class="name notice-title">{{ item.title }}</text>
          <text class="meta">{{ item.content }}</text>
        </view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onPullDownRefresh, onShow, onUnload } from '@dcloudio/uni-app'
import { conversations, matchesReceived, messageSummary, notifications, readAllNotifications, respondMatch } from '@/api'
import Avatar from '@/components/Avatar.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useAppStore } from '@/stores/app'
import type { Conversation, MatchItem, MessageSummary, NoticeItem } from '@/types/models'
import { formatTime, matchStatusText, noticeCategory } from '@/utils/format'
import { goLogin } from '@/utils/nav'
import { ensureOfflineQuota } from '@/utils/subscribe'
import { chatSocket } from '@/utils/ws'

const store = useAppStore()
const tab = ref<'chat' | 'match' | 'notice'>('chat')
const chats = ref<Conversation[]>([])
const matches = ref<MatchItem[]>([])
const notices = ref<NoticeItem[]>([])
const summary = ref<MessageSummary>({
  unread_chats: 0,
  pending_matches: 0,
  unread_notifications: 0,
  total_badge: 0,
})
let offReconnect: (() => void) | null = null
let offMessage: (() => void) | null = null
let offMatch: (() => void) | null = null

function timeText(value?: string | null) {
  return formatTime(value)
}
function statusText(status: string) {
  if (status === 'pending_reply') return '等待回复'
  if (status === 'active') return '畅聊中'
  if (status === 'rejected') return '已拒绝'
  if (status === 'blocked') return '已拉黑'
  return ''
}
function matchText(status: string) {
  return matchStatusText(status)
}
function categoryText(category: string) {
  return noticeCategory(category)
}

async function syncAfterReconnect() {
  if (!store.token) return
  await loadAll()
}

async function loadAll() {
  if (!store.token) {
    uni.stopPullDownRefresh()
    return
  }
  try {
    const [sum, conv, received, notice] = await Promise.all([
      messageSummary(),
      conversations(),
      matchesReceived(),
      notifications(),
    ])
    summary.value = sum
    store.badges = sum
    chats.value = conv.items || []
    matches.value = received.items || []
    notices.value = notice.items || []
  } catch (err) {
    /* 请求层提示 */
  } finally {
    uni.stopPullDownRefresh()
  }
}

function openChat(id: number | null) {
  if (!id) return
  uni.navigateTo({ url: `/pages/chat/room?id=${id}` })
}

async function respond(item: MatchItem, action: 'accept' | 'reject') {
  try {
    const result = await respondMatch(item.id, action)
    if (action === 'accept' && result.conversation_id) {
      uni.navigateTo({ url: `/pages/chat/room?id=${result.conversation_id}` })
    }
    await loadAll()
    store.refreshBadges()
  } catch (err) {
    /* 请求层提示 */
  }
}

async function readAll() {
  try {
    await readAllNotifications()
    await loadAll()
    store.refreshBadges()
  } catch (err) {
    /* 请求层提示 */
  }
}

onShow(() => {
  if (!offReconnect) {
    offReconnect = chatSocket.on('reconnected', () => {
      syncAfterReconnect()
    })
    offMessage = chatSocket.on('new_message', () => syncAfterReconnect())
    offMatch = chatSocket.on('match_request', () => syncAfterReconnect())
  }
  if (store.token) {
    ensureOfflineQuota('message')
    loadAll()
  }
})

onPullDownRefresh(() => loadAll())

onUnload(() => {
  if (offReconnect) offReconnect()
  if (offMessage) offMessage()
  if (offMatch) offMatch()
})
</script>

<style scoped>
.chat {
  display: flex;
  align-items: center;
}

.body {
  flex: 1;
  min-width: 0;
  margin-left: 16rpx;
}

.name {
  font-size: 30rpx;
  font-weight: 650;
}

.preview {
  flex: 1;
  margin-top: 8rpx;
  color: #8d746e;
  font-size: 24rpx;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.count,
.badge {
  min-width: 32rpx;
  margin-left: 8rpx;
  padding: 0 8rpx;
  border-radius: 999rpx;
  color: #fff;
  background: #e11d48;
  font-size: 20rpx;
  line-height: 32rpx;
  text-align: center;
}

.badge {
  display: inline-block;
  vertical-align: middle;
}

.actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 16rpx;
}

.small {
  width: 180rpx;
  height: 68rpx;
  margin-left: 16rpx;
  font-size: 26rpx;
}

.small-block {
  height: 68rpx;
  margin-top: 16rpx;
  font-size: 26rpx;
}

.head {
  margin-bottom: 12rpx;
}

.notice-title {
  display: block;
  margin-top: 12rpx;
}

.unread {
  border-color: rgba(225, 29, 72, 0.25);
}
</style>
