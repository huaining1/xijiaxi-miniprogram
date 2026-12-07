<script setup lang="ts">
import PhotoList from '@/components/PhotoList.vue'
import { asPhotoList, formatProfileValue, mediaUrl } from '@/utils/format'

defineProps<{
  fieldKey: string
  value: unknown
  age?: number | null
}>()
</script>

<template>
  <PhotoList v-if="fieldKey === 'photos'" :photos="asPhotoList(value)" />
  <el-image
    v-else-if="fieldKey === 'avatar_url' && typeof value === 'string' && value"
    :src="mediaUrl(value)"
    :preview-src-list="[mediaUrl(value)]"
    fit="cover"
    preview-teleported
    class="avatar"
  />
  <span v-else class="pre">{{ formatProfileValue(fieldKey, value, age) }}</span>
</template>

<style scoped>
.pre {
  white-space: pre-wrap;
  word-break: break-word;
}
.avatar {
  width: 64px;
  height: 64px;
  border-radius: 12px;
}
</style>
