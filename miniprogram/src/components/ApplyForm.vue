<template>
  <view class="card inner">
    <view class="field">
      <text class="label"><text class="req">*</text> 姓名</text>
      <input v-model="form.real_name" class="input" maxlength="32" placeholder="真实姓名" placeholder-class="ph" />
    </view>
    <view class="field">
      <text class="label"><text class="req">*</text> 微信号</text>
      <input v-model="form.wechat_id" class="input" maxlength="64" placeholder="方便平台联系" placeholder-class="ph" />
    </view>
    <view class="field">
      <text class="label"><text class="req">*</text> 城市</text>
      <input v-model="form.city" class="input" maxlength="64" placeholder="所在城市" placeholder-class="ph" />
    </view>
    <view class="field">
      <text class="label">简介</text>
      <textarea v-model="form.intro" class="textarea" maxlength="500" placeholder="介绍你的服务经验" placeholder-class="ph" />
    </view>
    <button class="btn btn-primary btn-block" hover-class="btn-hover" :disabled="submitting" @click="emit('submit')">提交申请</button>
  </view>
</template>

<script setup lang="ts">
defineProps({
  form: { type: Object, required: true },
  submitting: { type: Boolean, default: false },
})
const emit = defineEmits(['submit'])
</script>

<style scoped>
.inner {
  padding: 0;
  margin: 0;
  background: transparent;
  box-shadow: none;
  border: none;
}
</style>
