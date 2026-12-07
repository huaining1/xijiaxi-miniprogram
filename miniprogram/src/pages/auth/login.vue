<template>
  <view class="screen">
    <view class="brand">
      <text class="seal">喜</text>
      <text class="kicker">喜 + 喜</text>
      <text class="h1">{{ mode === 'login' ? '欢迎回来' : '创建账号' }}</text>
      <text class="muted">真实实名，同城严肃婚恋</text>
    </view>

    <view class="card">
      <view class="seg">
        <view class="seg-item" :class="{ on: mode === 'login' }" @click="mode = 'login'">登录</view>
        <view class="seg-item" :class="{ on: mode === 'register' }" @click="mode = 'register'">注册</view>
      </view>
      <view class="field">
        <text class="label">手机号</text>
        <input v-model="phone" class="input" type="number" maxlength="11" placeholder="请输入手机号" placeholder-class="ph" />
      </view>
      <view class="field">
        <text class="label">密码</text>
        <input v-model="password" class="input" password maxlength="64" placeholder="至少 6 位" placeholder-class="ph" />
      </view>
      <view v-if="mode === 'register'" class="field">
        <text class="label">昵称</text>
        <input v-model="nickname" class="input" maxlength="32" placeholder="怎么称呼你" placeholder-class="ph" />
      </view>
      <view v-if="mode === 'register'" class="field">
        <text class="label">性别</text>
        <view class="chips">
          <text class="chip" :class="{ on: gender === 'female' }" @click="gender = 'female'">女</text>
          <text class="chip" :class="{ on: gender === 'male' }" @click="gender = 'male'">男</text>
        </view>
      </view>
      <view v-if="invite.invite_code" class="banner">已识别邀请码 {{ invite.invite_code }} · {{ invite.channel }}</view>

      <view class="terms" @click="agreed = !agreed">
        <view class="box" :class="{ on: agreed }">{{ agreed ? '✓' : '' }}</view>
        <text class="terms-text">
          我已阅读并同意
          <text class="link" @click.stop="openLegal('terms')">《用户服务协议》</text>
          与
          <text class="link" @click.stop="openLegal('privacy')">《隐私政策》</text>
        </text>
      </view>
      <button class="btn btn-primary btn-block" hover-class="btn-hover" :disabled="submitting" @click="submit">
        {{ mode === 'login' ? '登录' : '注册并进入' }}
      </button>
      <button class="btn btn-ghost btn-block wx" hover-class="btn-hover" :disabled="submitting" @click="wechatLogin">
        {{ mp ? '微信一键登录' : '微信模拟一键登录' }}
      </button>
    </view>

    <view class="card">
      <text class="h2">本地演示账号</text>
      <text class="muted demo-tip">密码均为 Demo@123456，勾选协议后可一键填入并登录</text>
      <view v-for="demo in demos" :key="demo.phone" class="demo" @click="useDemo(demo)">
        <view>
          <text class="demo-name">{{ demo.label }}</text>
          <text class="meta">{{ demo.phone }} / {{ demo.password }}</text>
          <text class="meta">{{ demo.hint }}</text>
        </view>
        <text class="link">使用</text>
      </view>
    </view>

    <LegalDialog :show="legalOpen" :title="legalTitle" :content="legalContent" @close="legalOpen = false" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { login, register, wxLogin } from '@/api'
import LegalDialog from '@/components/LegalDialog.vue'
import { DEMO_ACCOUNTS, FALLBACK_PRIVACY, FALLBACK_TERMS } from '@/constants/options'
import { useAppStore } from '@/stores/app'
import { isMpWeixin } from '@/utils/env'
import { notify } from '@/utils/feedback'
import { captureInvite, storedInvite } from '@/utils/invite'
import { finishLogin } from '@/utils/nav'
import { chatSocket } from '@/utils/ws'

const store = useAppStore()
const demos = DEMO_ACCOUNTS
const mode = ref<'login' | 'register'>('login')
const phone = ref('')
const password = ref('')
const nickname = ref('')
const gender = ref<'male' | 'female' | ''>('')
const agreed = ref(false)
const submitting = ref(false)
const redirect = ref('')
const invite = ref(storedInvite())
const mp = ref(false)
const legalOpen = ref(false)
const legalKind = ref<'terms' | 'privacy'>('terms')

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

function ensureTerms() {
  if (agreed.value) return true
  notify('请先阅读并同意《用户服务协议》和《隐私政策》')
  return false
}

async function afterAuth(token: string, userId: number, isNew: boolean) {
  store.applySession(token, userId)
  try {
    await store.refreshMe()
  } catch (err) {
    /* 资料稍后在「我的」里刷新 */
  }
  chatSocket.connect()
  store.refreshBadges()
  finishLogin(redirect.value, isNew)
}

async function submit() {
  if (!ensureTerms() || submitting.value) return
  const mobile = phone.value.trim()
  if (!/^1\d{10}$/.test(mobile)) {
    notify('请输入 11 位手机号')
    return
  }
  if (password.value.trim().length < 6) {
    notify('密码至少 6 位')
    return
  }
  submitting.value = true
  try {
    if (mode.value === 'register') {
      if (!nickname.value.trim()) {
        notify('请填写昵称')
        return
      }
      if (gender.value !== 'male' && gender.value !== 'female') {
        notify('请选择性别')
        return
      }
      const result = await register({
        phone: mobile,
        password: password.value,
        nickname: nickname.value.trim(),
        gender: gender.value,
        invite_code: invite.value.invite_code || null,
        channel: invite.value.channel,
        agreed_terms: true,
      })
      await afterAuth(result.access_token, result.user_id, true)
      return
    }
    const result = await login({
      phone: mobile,
      password: password.value,
      agreed_terms: true,
    })
    await afterAuth(result.access_token, result.user_id, false)
  } catch (err) {
    /* 请求层已提示 */
  } finally {
    submitting.value = false
  }
}

async function obtainCode() {
  if (isMpWeixin()) {
    const res: any = await new Promise((resolve, reject) => {
      uni.login({
        provider: 'weixin',
        success: resolve,
        fail: reject,
      })
    })
    if (!res || !res.code) throw new Error('未获取到微信登录凭证')
    return String(res.code)
  }
  if (store.publicConfig && store.publicConfig.mock_external_services === false) {
    throw new Error('请在微信小程序内使用微信一键登录')
  }
  return `h5_mock_${Date.now()}`
}

async function wechatLogin() {
  if (!ensureTerms() || submitting.value) return
  submitting.value = true
  try {
    const code = await obtainCode()
    const payload: Record<string, unknown> = {
      code,
      agreed_terms: true,
      invite_code: invite.value.invite_code || null,
      channel: invite.value.channel,
    }
    if (nickname.value.trim()) payload.nickname = nickname.value.trim()
    if (gender.value === 'male' || gender.value === 'female') payload.gender = gender.value
    const result = await wxLogin(payload)
    await afterAuth(result.access_token, result.user_id, !!result.is_new_user)
  } catch (err: any) {
    if (!err || err.name !== 'ApiError') notify((err && err.message) || '微信登录失败')
  } finally {
    submitting.value = false
  }
}

function useDemo(demo: { phone: string; password: string }) {
  mode.value = 'login'
  phone.value = demo.phone
  password.value = demo.password
  if (!agreed.value) {
    notify('请先勾选协议，再使用演示账号')
    return
  }
  submit()
}

onLoad((query) => {
  captureInvite(query as Record<string, string | undefined>)
  invite.value = storedInvite()
  mp.value = isMpWeixin()
  if (!store.publicConfig) store.loadConfig()
  if (query && query.mode === 'register') mode.value = 'register'
  if (query && query.redirect) redirect.value = String(query.redirect)
  uni.setNavigationBarTitle({ title: mode.value === 'register' ? '注册' : '登录' })
})
</script>

<style scoped>
.brand {
  padding: 12rpx 8rpx 28rpx;
}

.seal {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 88rpx;
  height: 88rpx;
  margin-bottom: 16rpx;
  border-radius: 28rpx;
  color: #fff;
  font-size: 40rpx;
  font-weight: 700;
  background: linear-gradient(160deg, #fb7185, #e11d48);
  box-shadow: 0 12rpx 28rpx rgba(225, 29, 72, 0.25);
}

.terms {
  display: flex;
  align-items: flex-start;
  margin: 8rpx 0 24rpx;
}

.box {
  width: 36rpx;
  height: 36rpx;
  margin-right: 12rpx;
  border-radius: 10rpx;
  border: 1rpx solid rgba(225, 29, 72, 0.4);
  color: #fff;
  font-size: 22rpx;
  line-height: 36rpx;
  text-align: center;
  flex-shrink: 0;
}

.box.on {
  background: #e11d48;
  border-color: #e11d48;
}

.terms-text {
  flex: 1;
  color: #6d564f;
  font-size: 24rpx;
  line-height: 1.6;
}

.wx {
  margin-top: 16rpx;
}

.demo-tip {
  display: block;
  margin: 8rpx 0 12rpx;
}

.demo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18rpx 0;
  border-top: 1rpx solid rgba(225, 29, 72, 0.06);
}

.demo-name {
  display: block;
  font-size: 28rpx;
  font-weight: 650;
}
</style>
