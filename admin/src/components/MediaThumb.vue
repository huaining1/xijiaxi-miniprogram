<script setup lang="ts">
import { computed } from 'vue'
import { mediaUrl } from '@/utils/format'

const props = withDefaults(defineProps<{ url?: string; size?: number }>(), {
  url: '',
  size: 72,
})
const src = computed(() => mediaUrl(props.url))
</script>

<template>
  <el-image
    v-if="src"
    :src="src"
    :preview-src-list="[src]"
    fit="cover"
    preview-teleported
    class="thumb"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <template #error>
      <a class="fallback" :href="src" target="_blank" rel="noopener noreferrer">打开</a>
    </template>
  </el-image>
  <span v-else class="muted">无</span>
</template>

<style scoped>
.thumb {
  border-radius: 8px;
  background: #fff1f2;
}
.fallback {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  color: #e11d48;
  font-size: 12px;
}
</style>
