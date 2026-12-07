<template>
  <view class="empty">
    <text class="mark">喜</text>
    <text class="h2">{{ title }}</text>
    <text class="muted desc">{{ desc }}</text>
    <button v-if="action" class="btn btn-primary action" hover-class="btn-hover" @click="emit('action')">
      {{ action }}
    </button>
  </view>
</template>

<script setup lang="ts">
defineProps({
  title: { type: String, default: '暂无内容' },
  desc: { type: String, default: '' },
  action: { type: String, default: '' },
})
const emit = defineEmits(['action'])
</script>

<style scoped>
.mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 96rpx;
  height: 96rpx;
  margin-bottom: 16rpx;
  border-radius: 32rpx;
  color: #fff;
  font-size: 40rpx;
  font-weight: 700;
  background: linear-gradient(160deg, #fb7185, #e11d48);
}

.desc {
  display: block;
  margin-top: 8rpx;
}

.action {
  width: 320rpx;
  margin: 28rpx auto 0;
}
</style>
