<template>
  <view class="avatar" :style="{ width: size, height: size, borderRadius: radius }">
    <image v-if="shown" class="img" :src="shown" mode="aspectFill" @error="broken = true" />
    <text v-else class="letter">{{ letter }}</text>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { mediaUrl } from '@/utils/env'
import { initialOf } from '@/utils/format'

const props = defineProps({
  src: { type: String, default: '' },
  name: { type: String, default: '' },
  size: { type: String, default: '96rpx' },
  radius: { type: String, default: '28rpx' },
})

const broken = ref(false)
watch(
  () => props.src,
  () => {
    broken.value = false
  },
)

const shown = computed(() => (broken.value ? '' : mediaUrl(props.src)))
const letter = computed(() => initialOf(props.name))
</script>

<style scoped>
.avatar {
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
  background: linear-gradient(160deg, #ffe4e6, #f8e7c3);
  display: flex;
  align-items: center;
  justify-content: center;
}

.img {
  width: 100%;
  height: 100%;
}

.letter {
  color: #e11d48;
  font-size: 36rpx;
  font-weight: 700;
}
</style>
