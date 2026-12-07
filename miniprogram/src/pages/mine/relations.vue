<template>
  <view class="screen">
    <view class="seg">
      <view class="seg-item" :class="{ on: tab === 'follow' }" @click="tab = 'follow'">我的关注</view>
      <view class="seg-item" :class="{ on: tab === 'block' }" @click="tab = 'block'">黑名单</view>
    </view>
    <view v-if="tab === 'follow'">
      <view v-if="!followingList.length" class="card"><EmptyState title="还没有关注" desc="在嘉宾主页点击关注，方便以后再看" /></view>
      <view v-for="item in followingList" :key="item.user_id" class="card person">
        <Avatar :src="item.avatar_url || ''" :name="item.nickname" size="88rpx" />
        <view class="body" @click="open(item.user_id)">
          <text class="name">{{ item.nickname }}</text>
          <text class="meta">{{ profileMeta(item) }} {{ item.city || '' }}</text>
        </view>
      </view>
    </view>
    <view v-else>
      <view v-if="!blockedList.length" class="card"><EmptyState title="黑名单是空的" desc="拉黑后双方会从推荐和聊天中隐身" /></view>
      <view v-for="item in blockedList" :key="item.user_id" class="card person">
        <Avatar :src="item.avatar_url || ''" :name="item.nickname" size="88rpx" />
        <view class="body">
          <text class="name">{{ item.nickname }}</text>
          <text class="meta">{{ item.city || '已拉黑' }}</text>
        </view>
        <button class="btn btn-line mini" hover-class="btn-hover" @click="release(item.user_id)">解除</button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { blocked, following, unblock } from '@/api'
import Avatar from '@/components/Avatar.vue'
import EmptyState from '@/components/EmptyState.vue'
import type { Profile } from '@/types/models'
import { confirm, notify } from '@/utils/feedback'
import { profileMeta } from '@/utils/format'
import { requireLogin } from '@/utils/nav'

const tab = ref<'follow' | 'block'>('follow')
const followingList = ref<Profile[]>([])
const blockedList = ref<Profile[]>([])

async function load() {
  try {
    const [followRes, blockRes] = await Promise.all([following(), blocked()])
    followingList.value = followRes.items || []
    blockedList.value = blockRes.items || []
  } catch (err) {
    /* 请求层提示 */
  }
}

function open(id: number) {
  uni.navigateTo({ url: `/pages/user/detail?id=${id}` })
}

async function release(id: number) {
  const ok = await confirm('解除后，对方可以重新出现在推荐中。', '解除拉黑')
  if (!ok) return
  try {
    await unblock(id)
    notify('已解除拉黑')
    await load()
  } catch (err) {
    /* 请求层提示 */
  }
}

onShow(() => {
  if (!requireLogin('/pages/mine/relations')) return
  load()
})
</script>

<style scoped>
.person {
  display: flex;
  align-items: center;
}

.body {
  flex: 1;
  min-width: 0;
  margin-left: 16rpx;
}

.name {
  font-weight: 650;
}

.mini {
  width: 140rpx;
  height: 64rpx;
  font-size: 24rpx;
}
</style>
