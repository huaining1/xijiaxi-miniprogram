<template>
  <view class="gcard" @click="emit('open')">
    <Avatar :src="item.avatar_url || ''" :name="item.nickname" size="148rpx" radius="32rpx" />
    <view class="body">
      <view class="row">
        <text class="name">{{ item.nickname || '嘉宾' }}</text>
        <text v-if="detailed && item.is_vip" class="tag-gold">{{ vipLabel }}</text>
        <text v-if="detailed && item.is_realname_verified" class="tag-rose">已实名</text>
      </view>
      <text class="meta">{{ meta }}</text>
      <text v-if="item.city" class="meta">{{ item.city }}{{ item.district ? ' · ' + item.district : '' }}</text>
      <view v-if="detailed && item.match_score" class="score">契合度 {{ item.match_score }}</view>
      <view v-if="detailed && reasons.length" class="wrap reason">
        <text v-for="reason in reasons" :key="reason" class="tag-soft">{{ reason }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import Avatar from '@/components/Avatar.vue'
import type { Profile } from '@/types/models'
import { profileMeta, vipText } from '@/utils/format'

const props = defineProps({
  item: { type: Object, required: true },
  detailed: { type: Boolean, default: false },
})

const emit = defineEmits(['open'])
const profile = computed(() => props.item as Profile)
const item = profile
const meta = computed(() => profileMeta(profile.value))
const vipLabel = computed(() => vipText(profile.value.vip_level))
const reasons = computed(() => (Array.isArray(profile.value.match_reasons) ? profile.value.match_reasons : []))
</script>

<style scoped>
.gcard {
  display: flex;
  margin-bottom: 20rpx;
  padding: 22rpx;
  border-radius: 28rpx;
  background: #fff;
  box-shadow: 0 12rpx 36rpx rgba(120, 36, 48, 0.06);
}

.body {
  flex: 1;
  min-width: 0;
  margin-left: 20rpx;
}

.name {
  max-width: 240rpx;
  margin-right: 10rpx;
  font-size: 32rpx;
  font-weight: 650;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.score {
  display: inline-block;
  margin-top: 10rpx;
  padding: 4rpx 14rpx;
  border-radius: 999rpx;
  color: #e11d48;
  background: rgba(225, 29, 72, 0.08);
  font-size: 22rpx;
}

.reason {
  margin-top: 10rpx;
}
</style>
