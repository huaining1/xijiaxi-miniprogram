<script setup lang="ts">
import { computed } from 'vue'
import { mediaUrl } from '@/utils/format'

const props = defineProps<{ photos: string[] }>()
const sources = computed(() => props.photos.map((url) => mediaUrl(url)))
</script>

<template>
  <div v-if="sources.length" class="photos">
    <el-image
      v-for="(url, index) in sources"
      :key="`${url}-${index}`"
      :src="url"
      :preview-src-list="sources"
      :initial-index="index"
      fit="cover"
      preview-teleported
      class="photo"
    />
  </div>
  <span v-else class="muted">无</span>
</template>

<style scoped>
.photos {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.photo {
  width: 54px;
  height: 54px;
  border-radius: 8px;
}
</style>
