<template>
  <view v-if="show" class="mask" @click="emit('close')">
    <view class="dialog" @click.stop>
      <text class="h2">{{ title }}</text>
      <scroll-view scroll-y class="body">
        <text class="content">{{ content }}</text>
      </scroll-view>
      <button class="btn btn-primary" hover-class="btn-hover" @click="emit('close')">我已阅读</button>
    </view>
  </view>
</template>

<script setup lang="ts">
defineProps({
  show: { type: Boolean, default: false },
  title: { type: String, default: '' },
  content: { type: String, default: '' },
})
const emit = defineEmits(['close'])
</script>

<style scoped>
.mask {
  position: fixed;
  left: 0;
  right: 0;
  top: 0;
  bottom: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40rpx;
  background: rgba(58, 28, 32, 0.45);
}

.dialog {
  width: 100%;
  max-width: 640rpx;
  padding: 32rpx;
  border-radius: 28rpx;
  background: #fffdfb;
}

.body {
  height: 52vh;
  margin: 20rpx 0 24rpx;
}

.content {
  color: #5c463f;
  font-size: 26rpx;
  line-height: 1.7;
  white-space: pre-wrap;
}
</style>
