<template>
  <view class="screen">
    <view class="card">
      <text class="kicker">实名认证</text>
      <text class="h1">{{ title }}</text>
      <text class="muted desc">证件照仅用于人工审核，存放在私有目录，不会公开展示。身份证号仅以掩码保存。</text>
      <text v-if="record.real_name" class="meta">姓名 {{ record.real_name }}</text>
      <text v-if="record.id_card_masked" class="meta">证件 {{ record.id_card_masked }}</text>
      <text v-if="record.remark" class="meta">备注 {{ record.remark }}</text>
    </view>

    <view v-if="canSubmit" class="card">
      <view class="field">
        <text class="label"><text class="req">*</text> 真实姓名</text>
        <input v-model="realName" class="input" maxlength="32" placeholder="与证件一致" placeholder-class="ph" />
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 身份证号</text>
        <input v-model="idCard" class="input" maxlength="18" placeholder="15 或 18 位" placeholder-class="ph" />
      </view>
      <view class="photo" @click="pickCard">
        <image v-if="preview" :src="preview" mode="aspectFill" />
        <text v-else class="muted">上传证件照</text>
      </view>
      <button class="btn btn-primary btn-block" hover-class="btn-hover" :disabled="submitting" @click="submit">提交审核</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { getRealname, submitRealname } from '@/api'
import type { RealnameStatus } from '@/types/models'
import { notify } from '@/utils/feedback'
import { requireLogin } from '@/utils/nav'
import { uploadPrivateIdCard } from '@/utils/request'

const record = ref<RealnameStatus>({ status: 'unsubmitted' })
const realName = ref('')
const idCard = ref('')
const privatePath = ref('')
const preview = ref('')
const submitting = ref(false)

const canSubmit = computed(() => record.value.status === 'unsubmitted' || record.value.status === 'rejected')
const title = computed(() => {
  if (record.value.status === 'approved') return '已完成实名认证'
  if (record.value.status === 'pending') return '实名认证审核中'
  if (record.value.status === 'rejected') return '认证未通过，请重新提交'
  return '提交实名认证'
})

async function load() {
  try {
    record.value = await getRealname()
  } catch (err) {
    /* 请求层提示 */
  }
}

async function pickCard() {
  const chosen: any = await new Promise((resolve) => {
    uni.chooseImage({ count: 1, sizeType: ['compressed'], success: resolve, fail: () => resolve(null) })
  })
  const path = chosen && chosen.tempFilePaths && chosen.tempFilePaths[0]
  if (!path) return
  uni.showLoading({ title: '上传中', mask: true })
  try {
    const uploaded = await uploadPrivateIdCard(path)
    privatePath.value = uploaded.private_image_path
    preview.value = path
  } catch (err) {
    /* 请求层提示 */
  } finally {
    uni.hideLoading()
  }
}

async function submit() {
  if (realName.value.trim().length < 2) return notify('请填写真实姓名')
  if (idCard.value.trim().length < 15) return notify('请填写身份证号')
  if (!privatePath.value) return notify('请上传证件照')
  submitting.value = true
  try {
    record.value = await submitRealname({
      real_name: realName.value.trim(),
      id_card: idCard.value.trim(),
      private_image_path: privatePath.value,
    })
    notify('实名认证已提交')
    await load()
  } catch (err) {
    /* 请求层提示 */
  } finally {
    submitting.value = false
  }
}

onLoad(() => {
  if (!requireLogin('/pages/profile/realname')) return
  load()
})
</script>

<style scoped>
.desc {
  display: block;
  margin-top: 12rpx;
}

.photo {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 320rpx;
  margin-bottom: 24rpx;
  border-radius: 24rpx;
  overflow: hidden;
  background: #fff1ea;
}

.photo image {
  width: 100%;
  height: 100%;
}
</style>
