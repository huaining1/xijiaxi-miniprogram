<template>
  <view class="screen">
    <view v-if="!store.isLoggedIn" class="card">
      <EmptyState title="登录后查看我的" desc="资料、实名、会员和牵线额度都在这里" action="去登录" @action="goLogin('/pages/mine/index')" />
    </view>
    <template v-else>
      <view class="card profile">
        <Avatar :src="(user && user.avatar_url) || ''" :name="(user && user.nickname) || '喜'" size="128rpx" radius="40rpx" />
        <view class="info">
          <view class="row">
            <text class="h2">{{ (user && user.nickname) || '喜友' }}</text>
            <text v-if="user && user.is_vip" class="tag-gold">{{ vipLabel }}</text>
            <text v-if="user && user.is_realname_verified" class="tag-rose">已实名</text>
          </view>
          <text class="meta">{{ meta }}</text>
          <text v-if="user && user.vip_expire_at" class="meta">会员至 {{ vipExpire }}</text>
        </view>
      </view>

      <view v-if="auditBanner" :class="auditClass">{{ auditBanner }}</view>

      <view class="card">
        <view class="between">
          <text class="h2">牵线额度</text>
          <text class="muted">合计 {{ quota.total_remaining }} 次</text>
        </view>
        <view class="stats">
          <view class="stat">
            <text class="stat-num">{{ quota.daily_remaining }}</text>
            <text class="stat-label">今日剩余</text>
          </view>
          <view class="stat">
            <text class="stat-num">{{ quota.bonus_remaining }}</text>
            <text class="stat-label">赠送额度</text>
          </view>
          <view class="stat">
            <text class="stat-num">{{ quota.pack_remaining }}</text>
            <text class="stat-label">次卡剩余</text>
          </view>
        </view>
        <text class="meta">今日已用 {{ quota.daily_used }}/{{ quota.daily_limit }}，优先消耗当日额度</text>
      </view>

      <view class="card">
        <view class="menu" @click="go('/pages/profile/edit')">
          <text>编辑资料</text>
          <text class="arrow">›</text>
        </view>
        <view class="menu" @click="go('/pages/profile/realname')">
          <text>实名认证</text>
          <text class="muted">{{ user && user.is_realname_verified ? '已认证' : '去完成' }}</text>
        </view>
        <view class="menu" @click="go('/pages/store/index')">
          <text>会员与牵线次卡</text>
          <text class="arrow">›</text>
        </view>
        <view class="menu" @click="go('/pages/mine/relations')">
          <text>关注与黑名单</text>
          <text class="arrow">›</text>
        </view>
        <view class="menu" @click="go('/pages/mine/settings')">
          <text>设置</text>
          <text class="arrow">›</text>
        </view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { getQuota } from '@/api'
import Avatar from '@/components/Avatar.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useAppStore } from '@/stores/app'
import type { QuotaSnapshot } from '@/types/models'
import { auditText, formatDate, profileMeta, vipText } from '@/utils/format'
import { goLogin } from '@/utils/nav'

const store = useAppStore()
const quota = ref<QuotaSnapshot>({
  daily_limit: 0,
  daily_used: 0,
  daily_remaining: 0,
  bonus_remaining: 0,
  pack_remaining: 0,
  total_remaining: 0,
  next_consume_source: 'none',
  is_vip: false,
  vip_level: 0,
  packs: [],
})

const user = computed(() => store.user)
const vipLabel = computed(() => vipText(user.value ? user.value.vip_level : 0))
const meta = computed(() => (user.value ? profileMeta(user.value) : ''))
const vipExpire = computed(() => formatDate(user.value ? user.value.vip_expire_at : ''))
const auditBanner = computed(() => {
  const current = user.value
  if (!current) return ''
  if (current.has_pending_edit) return '资料修改待审：审核期间首页继续展示上一版已过审资料'
  if (current.profile_audit_status === 'pending') return '资料审核中，通过后才会进入推荐'
  if (current.profile_audit_status === 'rejected') {
    return `资料未通过${current.profile_audit_remark ? '：' + current.profile_audit_remark : ''}`
  }
  if (!current.is_realname_verified) return '完成实名认证后才能发起牵线与聊天'
  return `资料${auditText(current.profile_audit_status)} · 完整度 ${current.completeness_score || 0}%`
})
const auditClass = computed(() => {
  const current = user.value
  if (!current) return 'banner'
  if (current.profile_audit_status === 'rejected') return 'banner-warn'
  if (current.is_vip) return 'banner-gold'
  return 'banner'
})

function go(url: string) {
  uni.navigateTo({ url })
}

async function refresh() {
  if (!store.token) {
    uni.stopPullDownRefresh()
    return
  }
  try {
    await store.refreshMe()
    quota.value = await getQuota()
  } catch (err) {
    /* 请求层提示 */
  } finally {
    uni.stopPullDownRefresh()
  }
}

onShow(() => refresh())
onPullDownRefresh(() => refresh())
</script>

<style scoped>
.profile {
  display: flex;
  align-items: center;
}

.info {
  flex: 1;
  min-width: 0;
  margin-left: 20rpx;
}
</style>
