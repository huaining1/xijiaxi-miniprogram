<template>
  <view class="screen">
    <view class="card">
      <text class="h2">补填红娘邀请码</text>
      <text class="muted desc">注册 7 天内且尚未消费，可补绑一次。保护期 {{ protectDays }} 天。</text>
      <text v-if="store.user && store.user.bound_inviter_matchmaker_id" class="meta">
        已绑定红娘 #{{ store.user.bound_inviter_matchmaker_id }}
        <text v-if="store.user.invite_expire_at">，至 {{ formatDate(store.user.invite_expire_at) }}</text>
      </text>
      <view class="field">
        <input v-model="code" class="input" maxlength="24" placeholder="例如 XX888888" placeholder-class="ph" />
      </view>
      <button class="btn btn-primary btn-block" hover-class="btn-hover" @click="bind">确认绑定</button>
    </view>

    <view class="card">
      <view class="menu" @click="openLegal('terms')"><text>用户服务协议</text><text class="arrow">›</text></view>
      <view class="menu" @click="openLegal('privacy')"><text>隐私政策</text><text class="arrow">›</text></view>
    </view>

    <view class="card">
      <view class="menu" @click="deactivateAccount"><text class="danger">注销账号</text><text class="arrow">›</text></view>
      <view class="menu" @click="logout"><text>退出登录</text><text class="arrow">›</text></view>
    </view>

    <LegalDialog :show="legalOpen" :title="legalTitle" :content="legalContent" @close="legalOpen = false" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { bindInvite, deactivate } from '@/api'
import LegalDialog from '@/components/LegalDialog.vue'
import { FALLBACK_PRIVACY, FALLBACK_TERMS } from '@/constants/options'
import { useAppStore } from '@/stores/app'
import { confirm, notify } from '@/utils/feedback'
import { formatDate } from '@/utils/format'
import { storedInvite } from '@/utils/invite'
import { requireLogin } from '@/utils/nav'

const store = useAppStore()
const code = ref('')
const legalOpen = ref(false)
const legalKind = ref<'terms' | 'privacy'>('terms')
const protectDays = computed(() => (store.publicConfig && store.publicConfig.invite_protect_days) || 90)
const legalTitle = computed(() => (legalKind.value === 'terms' ? '用户服务协议' : '隐私政策'))
const legalContent = computed(() => {
  const config = store.publicConfig
  if (legalKind.value === 'terms') return (config && config.user_service_agreement) || FALLBACK_TERMS
  return (config && config.privacy_policy) || FALLBACK_PRIVACY
})

function openLegal(kind: 'terms' | 'privacy') {
  legalKind.value = kind
  legalOpen.value = true
}

async function bind() {
  const inviteCode = code.value.trim()
  if (inviteCode.length < 4) {
    notify('请填写有效邀请码')
    return
  }
  try {
    const channel = storedInvite().channel
    await bindInvite({ invite_code: inviteCode, channel })
    await store.refreshMe()
    notify('邀请码已绑定')
  } catch (err) {
    /* 请求层提示 */
  }
}

async function deactivateAccount() {
  const first = await confirm('注销后账号将被冻结，手机号与资料会脱敏，且不再被推荐。', '注销账号')
  if (!first) return
  const second = await confirm('请再次确认：注销后不可恢复。', '二次确认')
  if (!second) return
  try {
    const result = await deactivate()
    notify(result.message || '账号已注销')
    store.logout()
    uni.switchTab({ url: '/pages/discovery/index' })
  } catch (err) {
    /* 请求层提示 */
  }
}

function logout() {
  store.logout()
  notify('已退出登录')
  uni.switchTab({ url: '/pages/discovery/index' })
}

onShow(() => {
  if (!requireLogin('/pages/mine/settings')) return
  if (!store.publicConfig) store.loadConfig()
  if (!store.user) store.refreshMe()
})
</script>

<style scoped>
.desc {
  display: block;
  margin: 8rpx 0 16rpx;
}
</style>
