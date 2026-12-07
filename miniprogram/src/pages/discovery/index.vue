<template>
  <view class="screen">
    <view class="hero between">
      <view>
        <text class="kicker">喜 + 喜</text>
        <text class="h1">真实实名 · 同城婚恋</text>
        <text class="muted">先看看合拍的人，登录后可看匹配理由</text>
      </view>
      <button class="btn btn-ghost filter-btn" hover-class="btn-hover" @click="openFilter">筛选</button>
    </view>

    <view v-if="filtering" class="banner between">
      <text>正在使用筛选结果</text>
      <text class="link" @click="clearFilter">清除</text>
    </view>
    <view v-else-if="!store.isLoggedIn" class="banner">
      游客可浏览脱敏推荐。查看主页、筛选和牵线需要登录。
    </view>

    <view v-if="loading && !items.length" class="empty"><text class="muted">正在寻找同城嘉宾…</text></view>
    <GuestCard
      v-for="item in items"
      :key="item.user_id"
      :item="item"
      :detailed="detailed"
      @open="openUser(item)"
    />
    <EmptyState
      v-if="!loading && !items.length"
      title="暂时没有合适的嘉宾"
      desc="换个筛选条件，或稍后再来看看"
      action="重新推荐"
      @action="clearFilter"
    />
    <view v-if="loading && items.length" class="muted more">加载中…</view>
    <view v-else-if="items.length && !hasMore" class="muted more">已经到底了</view>

    <Sheet :show="filterOpen" @close="filterOpen = false">
      <text class="h2">基础筛选</text>
      <text class="muted sheet-tip">城市、年龄、身高、学历，以及只看已实名</text>
      <view class="field">
        <text class="label">城市</text>
        <input v-model="draft.city" class="input" placeholder="例如杭州" placeholder-class="ph" />
        <view class="chips city-chips">
          <text
            v-for="city in cities"
            :key="city"
            class="chip"
            :class="{ on: draft.city === city }"
            @click="draft.city = city"
          >{{ city }}</text>
        </view>
      </view>
      <view class="field">
        <text class="label">性别</text>
        <view class="chips">
          <text class="chip" :class="{ on: draft.gender === '' }" @click="draft.gender = ''">不限</text>
          <text class="chip" :class="{ on: draft.gender === 'female' }" @click="draft.gender = 'female'">女</text>
          <text class="chip" :class="{ on: draft.gender === 'male' }" @click="draft.gender = 'male'">男</text>
        </view>
      </view>
      <view class="between">
        <view class="field half">
          <text class="label">最小年龄</text>
          <input v-model="draft.age_min" class="input" type="number" placeholder="22" placeholder-class="ph" />
        </view>
        <view class="field half">
          <text class="label">最大年龄</text>
          <input v-model="draft.age_max" class="input" type="number" placeholder="35" placeholder-class="ph" />
        </view>
      </view>
      <view class="between">
        <view class="field half">
          <text class="label">最低身高</text>
          <input v-model="draft.height_min" class="input" type="number" placeholder="160" placeholder-class="ph" />
        </view>
        <view class="field half">
          <text class="label">最高身高</text>
          <input v-model="draft.height_max" class="input" type="number" placeholder="185" placeholder-class="ph" />
        </view>
      </view>
      <view class="field">
        <text class="label">学历</text>
        <picker mode="selector" :range="educationOptions" :value="educationIndex" @change="onEducation">
          <view class="picker-value">{{ draft.education || '不限' }}</view>
        </picker>
      </view>
      <view class="between field">
        <text class="label">仅看已实名</text>
        <switch :checked="draft.verified_only" color="#e11d48" @change="onVerified" />
      </view>
      <button class="btn btn-primary btn-block" hover-class="btn-hover" @click="applyFilter">查看筛选结果</button>
    </Sheet>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onPullDownRefresh, onReachBottom, onShow } from '@dcloudio/uni-app'
import { filterUsers, recommend } from '@/api'
import EmptyState from '@/components/EmptyState.vue'
import GuestCard from '@/components/GuestCard.vue'
import Sheet from '@/components/Sheet.vue'
import { CITIES, EDUCATIONS } from '@/constants/options'
import { useAppStore } from '@/stores/app'
import type { Profile } from '@/types/models'
import { notify } from '@/utils/feedback'
import { goLogin } from '@/utils/nav'

const store = useAppStore()
const cities = CITIES
const educationOptions = ['不限'].concat(EDUCATIONS)
const items = ref<Profile[]>([])
const page = ref(1)
const total = ref(0)
const loading = ref(false)
const filtering = ref(false)
const detailed = ref(false)
const filterOpen = ref(false)
const seenToken = ref('')
const started = ref(false)
const draft = reactive({
  city: '',
  gender: '',
  age_min: '',
  age_max: '',
  height_min: '',
  height_max: '',
  education: '',
  verified_only: false,
})

const hasMore = computed(() => items.value.length < total.value)
const educationIndex = computed(() => {
  const index = educationOptions.indexOf(draft.education || '不限')
  return index < 0 ? 0 : index
})

function oppositeGender() {
  const gender = store.user && store.user.gender
  if (gender === 'male') return 'female'
  if (gender === 'female') return 'male'
  return ''
}

function openFilter() {
  if (!draft.gender) draft.gender = oppositeGender()
  filterOpen.value = true
}

function onEducation(event: any) {
  const value = educationOptions[Number(event.detail.value)] || '不限'
  draft.education = value === '不限' ? '' : value
}

function onVerified(event: any) {
  draft.verified_only = !!event.detail.value
}

function parseRange(value: string, min: number, max: number, label: string) {
  if (!value) return undefined
  const num = Number(value)
  if (!Number.isFinite(num) || num < min || num > max) {
    notify(`${label}需在 ${min}-${max} 之间`)
    return null
  }
  return num
}

async function load(reset: boolean) {
  if (loading.value) return
  loading.value = true
  const nextPage = reset ? 1 : page.value + 1
  try {
    const result = filtering.value
      ? await filterUsers({
          page: nextPage,
          page_size: 10,
          city: draft.city.trim() || undefined,
          gender: draft.gender || undefined,
          age_min: draft.age_min ? Number(draft.age_min) : undefined,
          age_max: draft.age_max ? Number(draft.age_max) : undefined,
          height_min: draft.height_min ? Number(draft.height_min) : undefined,
          height_max: draft.height_max ? Number(draft.height_max) : undefined,
          education: draft.education || undefined,
          verified_only: draft.verified_only || undefined,
        })
      : await recommend(nextPage, 10)
    total.value = result.total || 0
    page.value = result.page || nextPage
    detailed.value = !result.guest && !!store.token
    items.value = reset ? result.items || [] : items.value.concat(result.items || [])
  } catch (err) {
    if (reset) {
      items.value = []
      total.value = 0
    }
  } finally {
    loading.value = false
    uni.stopPullDownRefresh()
  }
}

function applyFilter() {
  if (!store.isLoggedIn) {
    filterOpen.value = false
    notify('登录后即可筛选')
    goLogin('/pages/discovery/index')
    return
  }
  const ageMin = parseRange(draft.age_min, 18, 80, '最小年龄')
  const ageMax = parseRange(draft.age_max, 18, 80, '最大年龄')
  const heightMin = parseRange(draft.height_min, 130, 230, '最低身高')
  const heightMax = parseRange(draft.height_max, 130, 230, '最高身高')
  if (ageMin === null || ageMax === null || heightMin === null || heightMax === null) return
  if (ageMin && ageMax && ageMin > ageMax) {
    notify('最小年龄不能大于最大年龄')
    return
  }
  if (heightMin && heightMax && heightMin > heightMax) {
    notify('最低身高不能大于最高身高')
    return
  }
  filtering.value = true
  filterOpen.value = false
  load(true)
}

function clearFilter() {
  filtering.value = false
  draft.city = ''
  draft.gender = ''
  draft.age_min = ''
  draft.age_max = ''
  draft.height_min = ''
  draft.height_max = ''
  draft.education = ''
  draft.verified_only = false
  load(true)
}

function openUser(item: Profile) {
  if (!store.isLoggedIn) {
    notify('登录后查看嘉宾主页')
    goLogin(`/pages/user/detail?id=${item.user_id}`)
    return
  }
  uni.navigateTo({ url: `/pages/user/detail?id=${item.user_id}` })
}

onShow(() => {
  const token = store.token
  if (!started.value || token !== seenToken.value) {
    started.value = true
    seenToken.value = token
    filtering.value = false
    load(true)
  }
})

onPullDownRefresh(() => load(true))
onReachBottom(() => {
  if (hasMore.value) load(false)
})
</script>

<style scoped>
.hero {
  align-items: flex-start;
  margin-bottom: 24rpx;
}

.filter-btn {
  width: 140rpx;
  height: 68rpx;
  margin-top: 8rpx;
  font-size: 26rpx;
}

.more {
  padding: 12rpx 0 24rpx;
  text-align: center;
}

.sheet-tip {
  display: block;
  margin: 8rpx 0 20rpx;
}

.city-chips {
  margin-top: 12rpx;
}

.half {
  width: 48%;
}
</style>
