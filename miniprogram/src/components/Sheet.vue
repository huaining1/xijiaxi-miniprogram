<template>
  <view v-if="show" class="mask" @click="emit('close')">
    <view class="panel" @click.stop>
      <view class="grab" />
      <slot />
    </view>
  </view>
</template>

<script setup lang="ts">
defineProps({
  show: { type: Boolean, default: false },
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
  z-index: 90;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(58, 28, 32, 0.45);
}

.panel {
  width: 100%;
  max-width: 480px;
  padding: 12rpx 32rpx calc(28rpx + env(safe-area-inset-bottom));
  border-radius: 36rpx 36rpx 0 0;
  background: #fffdfb;
  box-shadow: 0 -16rpx 50rpx rgba(80, 20, 30, 0.12);
}

.grab {
  width: 72rpx;
  height: 8rpx;
  margin: 8rpx auto 22rpx;
  border-radius: 999rpx;
  background: #f0d5cc;
}
</style>
