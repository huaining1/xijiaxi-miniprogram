<template>
  <view class="landing" :style="{ paddingTop: topPad + 'px' }">
    <view class="hero">
      <text class="seal">喜</text>
      <text class="kicker">喜 + 喜</text>
      <text class="h1">真实实名审核 · 同城严肃婚恋</text>
      <text class="muted">专属红娘邀请你，先看看同城精选嘉宾</text>
      <view class="trust">
        <text>人工实名</text>
        <text>资料双审</text>
        <text>同城推荐</text>
      </view>
    </view>

    <view v-if="!inviteCode && !preview" class="card">
      <text class="h2">输入邀请码</text>
      <input v-model="manualCode" class="input" maxlength="24" placeholder="例如 XX888888" placeholder-class="ph" />
      <button class="btn btn-primary btn-block gap" hover-class="btn-hover" @click="load(manualCode)">查看专属推荐</button>
    </view>

    <view v-if="errorText" class="banner-warn">{{ errorText }}</view>
    <view v-if="loading" class="card"><text class="muted">正在准备同城嘉宾…</text></view>

    <template v-if="preview">
      <view class="card maker">
        <text class="kicker">专属红娘</text>
        <text class="h2">{{ preview.matchmaker.real_name }} · {{ preview.matchmaker.level_name }}</text>
        <text class="meta">{{ preview.matchmaker.city }} · 微信 {{ preview.matchmaker.wechat_id }}</text>
        <text class="intro">{{ preview.matchmaker.intro }}</text>
        <text class="tag-gold">邀请码 {{ preview.invite_code }}</text>
      </view>

      <text class="section">同城精选</text>
      <view class="guests">
        <view v-for="guest in preview.guests" :key="guest.user_id" class="guest">
          <view class="mono">{{ initialOf(guest.nickname) }}</view>
          <text class="guest-name">{{ guest.nickname }}</text>
          <text class="meta">{{ guestLine(guest) }}</text>
          <text class="meta">{{ guest.education || '学历保密' }} · {{ guest.city || '同城' }}</text>
        </view>
      </view>
      <view v-if="!preview.guests.length" class="card"><text class="muted">红娘正在为你挑选同城嘉宾</text></view>

      <view class="card qr-card">
        <image class="qr" :src="preview.qrcode_data_url" mode="aspectFit" show-menu-by-longpress @click="saveQr" />
        <text class="muted center">长按二维码保存，微信扫码进入</text>
      </view>
    </template>

    <view class="cta">
      <button class="btn btn-primary btn-block" hover-class="btn-hover" @click="openMini">打开微信小程序找对象</button>
      <view class="cta-row">
        <text @click="saveQr">保存专属码</text>
        <text @click="copyCode">复制邀请码</text>
        <text @click="goRegister">H5 体验注册</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { getPromoPreview } from '@/api'
import type { Profile, PromoPreview } from '@/types/models'
import { isH5 } from '@/utils/env'
import { copyText, notify } from '@/utils/feedback'
import { initialOf } from '@/utils/format'
import { captureInvite, readUrlParam } from '@/utils/invite'

const preview = ref<PromoPreview | null>(null)
const inviteCode = ref('')
const manualCode = ref('')
const errorText = ref('')
const loading = ref(false)
const topPad = ref(24)

function guestLine(guest: Profile) {
  const parts: string[] = []
  if (guest.age) parts.push(`${guest.age}岁`)
  if (guest.height_cm) parts.push(`${guest.height_cm}cm`)
  return parts.join(' · ') || '资料保密'
}

async function load(code: string) {
  const value = (code || '').trim()
  if (value.length < 4) {
    errorText.value = '请输入有效邀请码'
    return
  }
  loading.value = true
  errorText.value = ''
  try {
    preview.value = await getPromoPreview(value)
    inviteCode.value = preview.value.invite_code
    captureInvite({ invite_code: preview.value.invite_code, channel: 'h5' })
  } catch (err: any) {
    preview.value = null
    errorText.value = (err && err.message) || '邀请码无效或红娘未通过审核'
  } finally {
    loading.value = false
  }
}

function openMini() {
  const link = preview.value && preview.value.url_link
  if (!link) {
    notify('请先加载有效邀请码')
    return
  }
  if (isH5() && typeof window !== 'undefined') {
    window.location.href = link
    return
  }
  copyText(link)
}

function copyCode() {
  const code = (preview.value && preview.value.invite_code) || inviteCode.value
  if (!code) {
    notify('暂无邀请码')
    return
  }
  copyText(code)
}

function saveQr() {
  const src = preview.value && preview.value.qrcode_data_url
  if (!src) {
    notify('二维码尚未生成')
    return
  }
  if (isH5()) {
    uni.previewImage({ urls: [src], current: src })
    return
  }
  const pure = src.replace(/^data:image\/\w+;base64,/, '')
  const base = (uni as any).env && (uni as any).env.USER_DATA_PATH
  if (!base) {
    uni.previewImage({ urls: [src], current: src })
    return
  }
  const filePath = `${base}/xijiaxi-qr.png`
  uni.getFileSystemManager().writeFile({
    filePath,
    data: pure,
    encoding: 'base64',
    success() {
      uni.saveImageToPhotosAlbum({
        filePath,
        success() {
          notify('二维码已保存')
        },
        fail() {
          uni.previewImage({ urls: [src], current: src })
        },
      })
    },
    fail() {
      uni.previewImage({ urls: [src], current: src })
    },
  })
}

function goRegister() {
  const code = (preview.value && preview.value.invite_code) || inviteCode.value || manualCode.value
  const query = code ? `?invite_code=${encodeURIComponent(code)}&channel=h5&mode=register` : '?mode=register&channel=h5'
  uni.navigateTo({ url: `/pages/auth/login${query}` })
}

onLoad((query) => {
  const sys = uni.getSystemInfoSync()
  topPad.value = (sys.statusBarHeight || 12) + 16
  captureInvite(query as Record<string, string | undefined>)
  const code = String((query && query.invite_code) || readUrlParam('invite_code') || '')
  inviteCode.value = code
  manualCode.value = code
  if (code) load(code)
})
</script>

<style scoped>
.landing {
  min-height: 100vh;
  max-width: 480px;
  margin: 0 auto;
  padding: 24rpx 28rpx calc(240rpx + env(safe-area-inset-bottom));
  background:
    radial-gradient(circle at top right, rgba(248, 231, 195, 0.9), transparent 42%),
    linear-gradient(180deg, #fff1f2 0%, #fff7f5 38%, #fff7f5 100%);
}

.seal {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 96rpx;
  height: 96rpx;
  margin-bottom: 18rpx;
  border-radius: 32rpx;
  color: #fff;
  font-size: 44rpx;
  font-weight: 700;
  background: linear-gradient(160deg, #fb7185, #e11d48);
  box-shadow: 0 16rpx 36rpx rgba(225, 29, 72, 0.24);
}

.hero {
  padding: 12rpx 8rpx 28rpx;
}

.trust {
  display: flex;
  margin-top: 18rpx;
}

.trust text {
  margin-right: 12rpx;
  padding: 8rpx 16rpx;
  border-radius: 999rpx;
  color: #9f1239;
  background: rgba(255, 255, 255, 0.8);
  font-size: 22rpx;
}

.intro {
  display: block;
  margin: 12rpx 0;
  color: #5c463f;
  line-height: 1.6;
}

.section {
  display: block;
  margin: 8rpx 8rpx 16rpx;
  font-size: 30rpx;
  font-weight: 650;
}

.guests {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
}

.guest {
  width: 48%;
  margin-bottom: 16rpx;
  padding: 22rpx;
  border-radius: 24rpx;
  background: #fff;
  box-shadow: 0 10rpx 28rpx rgba(120, 36, 48, 0.06);
}

.mono {
  width: 72rpx;
  height: 72rpx;
  border-radius: 24rpx;
  color: #e11d48;
  background: linear-gradient(160deg, #ffe4e6, #f8e7c3);
  text-align: center;
  line-height: 72rpx;
  font-weight: 700;
}

.guest-name {
  display: block;
  margin-top: 12rpx;
  font-weight: 650;
}

.qr-card {
  text-align: center;
}

.qr {
  width: 420rpx;
  height: 420rpx;
}

.center {
  display: block;
  text-align: center;
}

.gap {
  margin-top: 16rpx;
}

.cta {
  position: fixed;
  left: 50%;
  bottom: 0;
  width: 100%;
  max-width: 480px;
  transform: translateX(-50%);
  padding: 16rpx 28rpx calc(16rpx + env(safe-area-inset-bottom));
  background: rgba(255, 253, 251, 0.96);
  box-shadow: 0 -10rpx 30rpx rgba(90, 30, 40, 0.08);
}

.cta-row {
  display: flex;
  justify-content: space-between;
  margin-top: 14rpx;
  color: #e11d48;
  font-size: 24rpx;
}
</style>
