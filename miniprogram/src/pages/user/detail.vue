<template>
  <view v-if="profile" class="page pad-bottom">
    <swiper v-if="photos.length" class="swiper" circular indicator-dots indicator-active-color="#e11d48">
      <swiper-item v-for="photo in photos" :key="photo">
        <image class="hero" :src="photoUrl(photo)" mode="aspectFill" @click="preview(photo)" />
      </swiper-item>
    </swiper>
    <view v-else class="hero-empty">
      <Avatar :src="profile.avatar_url || ''" :name="profile.nickname" size="180rpx" radius="48rpx" />
    </view>
    <view v-if="photoLocked" class="lock-banner" @click="goStore">完整高清相册仅会员可见，去开通</view>

    <view class="screen">
      <view class="between">
        <view>
          <text class="h1">{{ profile.nickname }}</text>
          <text class="meta">{{ meta }}</text>
        </view>
        <view class="score" v-if="profile.match_score">{{ profile.match_score }}</view>
      </view>
      <view class="wrap badges">
        <text v-if="profile.is_realname_verified" class="tag-rose">已实名</text>
        <text v-if="profile.is_vip" class="tag-gold">{{ vipLabel }}</text>
        <text v-if="profile.city" class="tag-soft">{{ profile.city }}</text>
        <text class="tag-soft">{{ matchText }}</text>
      </view>

      <view class="card">
        <text class="h2">关于我</text>
        <text class="paragraph">{{ profile.bio || '还没有填写自我介绍' }}</text>
        <text v-if="locked('bio')" class="lock" @click="goStore">完整介绍仅会员可见</text>
      </view>

      <view class="card">
        <text class="h2">基础资料</text>
        <view class="grid">
          <text>年龄 {{ profile.age || '-' }}</text>
          <text>身高 {{ profile.height_cm || '-' }}cm</text>
          <text>学历 {{ profile.education || '-' }}</text>
          <text>城市 {{ profile.city || '-' }}</text>
          <text>区县 {{ profile.district || '-' }}</text>
          <text>婚姻 {{ profile.marital_status || '-' }}</text>
        </view>
      </view>

      <view class="card">
        <view class="between">
          <text class="h2">会员资料</text>
          <text v-if="hasVipLock" class="link" @click="goStore">开通会员</text>
        </view>
        <view class="lock-row">
          <text>年薪</text>
          <text>{{ locked('income_range') ? '会员可见' : profile.income_range || '-' }}</text>
        </view>
        <view class="lock-row">
          <text>职业</text>
          <text>{{ locked('occupation') ? '会员可见' : profile.occupation || '-' }}</text>
        </view>
        <view class="lock-row">
          <text>房产</text>
          <text>{{ locked('housing_status') ? '会员可见' : profile.housing_status || '-' }}</text>
        </view>
        <view class="lock-row">
          <text>车辆</text>
          <text>{{ locked('car_status') ? '会员可见' : profile.car_status || '-' }}</text>
        </view>
        <view class="lock-row">
          <text>最近活跃</text>
          <text>{{ locked('last_active_at') ? '会员可见' : activeText }}</text>
        </view>
      </view>

      <view class="card">
        <text class="h2">择偶标准</text>
        <text class="paragraph">
          {{ profile.pref_age_min || 18 }}-{{ profile.pref_age_max || 80 }} 岁 · {{ profile.pref_height_min || '-' }}cm 起 ·
          {{ profile.pref_city || '城市不限' }} · {{ profile.pref_education || '学历不限' }}
        </text>
        <text class="paragraph">{{ locked('pref_desc') ? '择偶细则仅会员可见' : profile.pref_desc || '暂无补充说明' }}</text>
      </view>
    </view>

    <view class="bottom-bar">
      <view class="tools">
        <text @click="toggleFollow">{{ profile.is_following ? '已关注' : '关注' }}</text>
        <text @click="doBlock">拉黑</text>
        <text @click="reportOpen = true">举报</text>
      </view>
      <button class="btn btn-primary" hover-class="btn-hover" @click="primaryAction">{{ primaryLabel }}</button>
    </view>

    <Sheet :show="greetOpen" @close="greetOpen = false">
      <text class="h2">打个招呼</text>
      <text class="muted tip">将消耗 1 次牵线额度，未回复前最多发送 2 条破冰消息</text>
      <textarea v-model="greeting" class="textarea" maxlength="200" />
      <button class="btn btn-primary btn-block" hover-class="btn-hover" :disabled="acting" @click="sendGreet">发起牵线</button>
    </Sheet>

    <Sheet :show="reportOpen" @close="reportOpen = false">
      <text class="h2">举报</text>
      <view class="chips reason">
        <text
          v-for="reason in reasons"
          :key="reason"
          class="chip"
          :class="{ on: reportReason === reason }"
          @click="reportReason = reason"
        >{{ reason }}</text>
      </view>
      <textarea v-model="reportDetail" class="textarea" maxlength="500" placeholder="补充说明（选填）" placeholder-class="ph" />
      <button class="btn btn-primary btn-block" hover-class="btn-hover" @click="submitReport">提交举报</button>
    </Sheet>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import { block, conversations, createMatch, follow, getUserProfile, reportUser, unfollow } from '@/api'
import Avatar from '@/components/Avatar.vue'
import Sheet from '@/components/Sheet.vue'
import { REPORT_REASONS } from '@/constants/options'
import { useAppStore } from '@/stores/app'
import type { Profile } from '@/types/models'
import { ApiError } from '@/utils/request'
import { mediaUrl } from '@/utils/env'
import { confirm, notify } from '@/utils/feedback'
import { formatTime, matchStatusText, profileMeta, vipText } from '@/utils/format'
import { requireLogin } from '@/utils/nav'
import { ensureOfflineQuota } from '@/utils/subscribe'

const store = useAppStore()
const reasons = REPORT_REASONS
const userId = ref(0)
const profile = ref<Profile | null>(null)
const greetOpen = ref(false)
const reportOpen = ref(false)
const greeting = ref('你好，看了你的资料很投缘，希望能进一步认识～')
const reportReason = ref(REPORT_REASONS[0])
const reportDetail = ref('')
const acting = ref(false)

const meta = computed(() => (profile.value ? profileMeta(profile.value) : ''))
const vipLabel = computed(() => vipText(profile.value ? profile.value.vip_level : 0))
const photos = computed(() => (profile.value && Array.isArray(profile.value.photos) ? profile.value.photos : []))
const photoLocked = computed(() => locked('photos'))
const hasVipLock = computed(() => !!(profile.value && profile.value.vip_locked_fields && profile.value.vip_locked_fields.length))
const activeText = computed(() => formatTime(profile.value ? profile.value.last_active_at : '') || '暂无')
const matchText = computed(() => matchStatusText(profile.value ? profile.value.match_status : 'none'))
const primaryLabel = computed(() => {
  const status = profile.value ? profile.value.match_status : 'none'
  if (status === 'accepted') return '继续聊天'
  if (status === 'pending') return '查看牵线'
  if (status === 'rejected') return '重新打招呼'
  return '打招呼'
})

function locked(field: string) {
  const fields = (profile.value && profile.value.vip_locked_fields) || []
  return fields.indexOf(field) >= 0
}
function photoUrl(path: string) {
  return mediaUrl(path)
}
function preview(current: string) {
  uni.previewImage({ current: mediaUrl(current), urls: photos.value.map((item) => mediaUrl(item)) })
}
function goStore() {
  uni.navigateTo({ url: '/pages/store/index' })
}

async function load() {
  if (!userId.value) return
  try {
    profile.value = await getUserProfile(userId.value)
    if (profile.value) uni.setNavigationBarTitle({ title: profile.value.nickname || '嘉宾主页' })
  } catch (err) {
    /* 请求层提示 */
  }
}

async function toggleFollow() {
  if (!profile.value) return
  try {
    if (profile.value.is_following) {
      await unfollow(profile.value.user_id)
      profile.value.is_following = false
    } else {
      await follow(profile.value.user_id)
      profile.value.is_following = true
    }
  } catch (err) {
    /* 请求层提示 */
  }
}

async function doBlock() {
  if (!profile.value) return
  const ok = await confirm('拉黑后双方将无法查看主页、牵线和聊天。', '确认拉黑')
  if (!ok) return
  try {
    await block(profile.value.user_id)
    notify('已拉黑')
    uni.navigateBack()
  } catch (err) {
    /* 请求层提示 */
  }
}

async function submitReport() {
  if (!profile.value) return
  if (reportReason.value.length < 2) {
    notify('请选择举报原因')
    return
  }
  try {
    const result = await reportUser({
      target_user_id: profile.value.user_id,
      reason: reportReason.value,
      detail: reportDetail.value.trim(),
      evidence_urls: [],
    })
    reportOpen.value = false
    notify(result.message || '举报已提交')
  } catch (err) {
    /* 请求层提示 */
  }
}

async function openExistingChat() {
  const list = await conversations()
  const hit = (list.items || []).find((item) => item.peer_user_id === userId.value)
  if (hit) {
    uni.navigateTo({ url: `/pages/chat/room?id=${hit.id}` })
    return true
  }
  return false
}

async function primaryAction() {
  const status = profile.value ? profile.value.match_status : 'none'
  if (status === 'pending' || status === 'accepted') {
    const opened = await openExistingChat()
    if (!opened) greetOpen.value = true
    return
  }
  greetOpen.value = true
}

async function sendGreet() {
  if (!profile.value || acting.value) return
  const text = greeting.value.trim()
  if (!text) {
    notify('请写一句打招呼')
    return
  }
  acting.value = true
  try {
    const result = await createMatch({ to_user_id: profile.value.user_id, greeting: text })
    await ensureOfflineQuota('match')
    greetOpen.value = false
    uni.navigateTo({ url: `/pages/chat/room?id=${result.conversation_id}` })
  } catch (err: any) {
    const message = (err && err.message) || '暂时无法牵线'
    if (err instanceof ApiError && (message.indexOf('实名') >= 0 || message.indexOf('资料') >= 0)) {
      const ok = await confirm(`${message}。现在去完善吗？`, '暂不可牵线')
      if (ok) {
        const me = store.user
        if (!me || me.profile_audit_status !== 'approved') uni.navigateTo({ url: '/pages/profile/edit' })
        else uni.navigateTo({ url: '/pages/profile/realname' })
      }
      return
    }
    notify(message)
  } finally {
    acting.value = false
  }
}

onLoad((query) => {
  userId.value = Number((query && query.id) || 0)
  if (!requireLogin(`/pages/user/detail?id=${userId.value}`)) return
  if (!store.user) store.refreshMe()
  load()
})

onShow(() => {
  if (userId.value && store.token) load()
})
</script>

<style scoped>
.page {
  min-height: 100vh;
}

.swiper,
.hero,
.hero-empty {
  width: 100%;
  height: 720rpx;
  background: #ffe4e6;
}

.hero-empty {
  display: flex;
  align-items: center;
  justify-content: center;
}

.lock-banner,
.lock {
  display: block;
  margin-top: 12rpx;
  color: #8a5a2a;
  font-size: 24rpx;
}

.lock-banner {
  padding: 16rpx 28rpx;
  background: #f8ecd4;
}

.badges {
  margin: 16rpx 0 8rpx;
}

.score {
  width: 96rpx;
  height: 96rpx;
  border-radius: 32rpx;
  color: #e11d48;
  background: #fff;
  text-align: center;
  line-height: 96rpx;
  font-size: 36rpx;
  font-weight: 700;
  box-shadow: 0 8rpx 20rpx rgba(225, 29, 72, 0.12);
}

.paragraph {
  display: block;
  margin-top: 12rpx;
  color: #5c463f;
  font-size: 28rpx;
  line-height: 1.7;
}

.grid {
  display: flex;
  flex-wrap: wrap;
  margin-top: 12rpx;
}

.grid text {
  width: 50%;
  margin-top: 12rpx;
  color: #5c463f;
  font-size: 26rpx;
}

.lock-row {
  display: flex;
  justify-content: space-between;
  margin-top: 16rpx;
  color: #5c463f;
  font-size: 26rpx;
}

.tools {
  display: flex;
  justify-content: space-around;
  margin-bottom: 12rpx;
  color: #6d564f;
  font-size: 24rpx;
}

.tip,
.reason {
  display: block;
  margin: 12rpx 0;
}
</style>
