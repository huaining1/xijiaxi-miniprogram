<template>
  <view class="screen pad-bottom">
    <view v-if="profile && profile.has_pending_edit" class="banner">修改已提交待审，审核期间仍展示上一版已过审资料。</view>
    <view v-else-if="profile && profile.profile_audit_status === 'rejected'" class="banner-warn">
      未通过{{ profile.profile_audit_remark ? '：' + profile.profile_audit_remark : '' }}
    </view>

    <view class="card">
      <text class="h2">头像与生活照</text>
      <view class="avatar-row" @click="pickAvatar">
        <Avatar :src="form.avatar_url" :name="form.nickname" size="128rpx" radius="36rpx" />
        <text class="link">更换真实头像</text>
      </view>
      <view class="photos">
        <view v-for="(photo, index) in form.photos" :key="photo + index" class="photo">
          <image :src="url(photo)" mode="aspectFill" />
          <text class="remove" @click="form.photos.splice(index, 1)">×</text>
        </view>
        <view v-if="form.photos.length < 9" class="photo add" @click="pickPhotos">+</view>
      </view>
      <text class="muted">至少 1 张生活照，最多 9 张</text>
    </view>

    <view class="card">
      <text class="h2">基础资料</text>
      <view class="field">
        <text class="label"><text class="req">*</text> 昵称</text>
        <input v-model="form.nickname" class="input" maxlength="32" placeholder="昵称" placeholder-class="ph" />
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 性别</text>
        <view class="chips">
          <text class="chip" :class="{ on: form.gender === 'female' }" @click="form.gender = 'female'">女</text>
          <text class="chip" :class="{ on: form.gender === 'male' }" @click="form.gender = 'male'">男</text>
        </view>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 出生年</text>
        <picker mode="selector" :range="yearLabels" :value="yearIndex" @change="onYear">
          <view class="picker-value">{{ form.birth_year || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 身高 cm</text>
        <picker mode="selector" :range="heightLabels" :value="heightIndex" @change="onHeight">
          <view class="picker-value">{{ form.height_cm || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 城市</text>
        <input v-model="form.city" class="input" maxlength="64" placeholder="所在城市" placeholder-class="ph" />
        <view class="chips top">
          <text v-for="city in cities" :key="city" class="chip" :class="{ on: form.city === city }" @click="form.city = city">{{ city }}</text>
        </view>
      </view>
      <view class="field">
        <text class="label">区县</text>
        <input v-model="form.district" class="input" maxlength="64" placeholder="选填" placeholder-class="ph" />
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 学历</text>
        <picker mode="selector" :range="educations" :value="indexOf(educations, form.education)" @change="onPick('education', educations, $event)">
          <view class="picker-value">{{ form.education || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 年薪</text>
        <picker mode="selector" :range="incomes" :value="indexOf(incomes, form.income_range)" @change="onPick('income_range', incomes, $event)">
          <view class="picker-value">{{ form.income_range || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label">职业 / 行业</text>
        <input v-model="form.occupation" class="input" maxlength="64" placeholder="选填" placeholder-class="ph" />
      </view>
      <view class="field">
        <text class="label">婚姻状况</text>
        <picker mode="selector" :range="marital" :value="indexOf(marital, form.marital_status)" @change="onPick('marital_status', marital, $event)">
          <view class="picker-value">{{ form.marital_status || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label">房产</text>
        <picker mode="selector" :range="housing" :value="indexOf(housing, form.housing_status)" @change="onPick('housing_status', housing, $event)">
          <view class="picker-value">{{ form.housing_status || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label">车辆</text>
        <picker mode="selector" :range="cars" :value="indexOf(cars, form.car_status)" @change="onPick('car_status', cars, $event)">
          <view class="picker-value">{{ form.car_status || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 自我介绍</text>
        <textarea v-model="form.bio" class="textarea" maxlength="500" placeholder="用几句话介绍自己" placeholder-class="ph" />
      </view>
    </view>

    <view class="card">
      <text class="h2">择偶标准</text>
      <view class="between">
        <view class="field half">
          <text class="label"><text class="req">*</text> 期望年龄起</text>
          <input v-model="form.pref_age_min" class="input" type="number" />
        </view>
        <view class="field half">
          <text class="label"><text class="req">*</text> 期望年龄止</text>
          <input v-model="form.pref_age_max" class="input" type="number" />
        </view>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 期望身高下限</text>
        <picker mode="selector" :range="heightLabels" :value="prefHeightIndex" @change="onPrefHeight">
          <view class="picker-value">{{ form.pref_height_min || '请选择' }} cm</view>
        </picker>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 期望城市</text>
        <input v-model="form.pref_city" class="input" maxlength="64" placeholder="例如杭州" placeholder-class="ph" />
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 期望学历</text>
        <picker mode="selector" :range="educations" :value="indexOf(educations, form.pref_education)" @change="onPick('pref_education', educations, $event)">
          <view class="picker-value">{{ form.pref_education || '请选择' }}</view>
        </picker>
      </view>
      <view class="field">
        <text class="label"><text class="req">*</text> 择偶说明</text>
        <textarea v-model="form.pref_desc" class="textarea" maxlength="500" placeholder="你希望遇见怎样的人" placeholder-class="ph" />
      </view>
    </view>

    <view class="bottom-bar">
      <button class="btn btn-primary btn-block" hover-class="btn-hover" :disabled="saving" @click="save">提交审核</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { getMyProfile, updateMyProfile } from '@/api'
import Avatar from '@/components/Avatar.vue'
import { BIRTH_YEARS, CARS, CITIES, EDUCATIONS, HEIGHTS, HOUSING, INCOMES, MARITAL } from '@/constants/options'
import { useAppStore } from '@/stores/app'
import type { Profile } from '@/types/models'
import { mediaUrl } from '@/utils/env'
import { notify } from '@/utils/feedback'
import { requireLogin } from '@/utils/nav'
import { uploadPublicImage } from '@/utils/request'

const store = useAppStore()
const cities = CITIES
const educations = EDUCATIONS
const incomes = INCOMES
const marital = MARITAL
const housing = HOUSING
const cars = CARS
const yearLabels = BIRTH_YEARS.map((item) => String(item))
const heightLabels = HEIGHTS.map((item) => String(item))
const profile = ref<Profile | null>(null)
const saving = ref(false)
const form = reactive({
  nickname: '',
  gender: '' as '' | 'male' | 'female',
  birth_year: 0,
  height_cm: 0,
  city: '',
  district: '',
  education: '',
  occupation: '',
  income_range: '',
  marital_status: '',
  housing_status: '',
  car_status: '',
  bio: '',
  avatar_url: '',
  photos: [] as string[],
  pref_age_min: '25',
  pref_age_max: '35',
  pref_height_min: 160,
  pref_city: '',
  pref_education: '',
  pref_desc: '',
})

const yearIndex = computed(() => Math.max(0, BIRTH_YEARS.indexOf(form.birth_year)))
const heightIndex = computed(() => Math.max(0, HEIGHTS.indexOf(form.height_cm)))
const prefHeightIndex = computed(() => Math.max(0, HEIGHTS.indexOf(Number(form.pref_height_min))))

function url(path: string) {
  return mediaUrl(path)
}
function indexOf(list: string[], value: string) {
  const index = list.indexOf(value)
  return index < 0 ? 0 : index
}
function onYear(event: any) {
  form.birth_year = BIRTH_YEARS[Number(event.detail.value)] || 0
}
function onHeight(event: any) {
  form.height_cm = HEIGHTS[Number(event.detail.value)] || 0
}
function onPrefHeight(event: any) {
  form.pref_height_min = HEIGHTS[Number(event.detail.value)] || 160
}
function onPick(key: 'education' | 'income_range' | 'marital_status' | 'housing_status' | 'car_status' | 'pref_education', list: string[], event: any) {
  form[key] = list[Number(event.detail.value)] || ''
}

function pickValue(pending: Record<string, unknown>, key: string, fallback: unknown) {
  if (pending[key] !== undefined && pending[key] !== null && pending[key] !== '') return pending[key]
  return fallback
}

function fill(data: Profile) {
  profile.value = data
  const pending = (data.pending_profile || {}) as Record<string, unknown>
  form.nickname = String(pickValue(pending, 'nickname', data.nickname || ''))
  const gender = String(pickValue(pending, 'gender', data.gender || ''))
  form.gender = gender === 'male' || gender === 'female' ? gender : ''
  form.birth_year = Number(pickValue(pending, 'birth_year', data.birth_year || 0))
  form.height_cm = Number(pickValue(pending, 'height_cm', data.height_cm || 0))
  form.city = String(pickValue(pending, 'city', data.city || ''))
  form.district = String(pickValue(pending, 'district', data.district || ''))
  form.education = String(pickValue(pending, 'education', data.education || ''))
  form.occupation = String(pickValue(pending, 'occupation', data.occupation || ''))
  form.income_range = String(pickValue(pending, 'income_range', data.income_range || ''))
  form.marital_status = String(pickValue(pending, 'marital_status', data.marital_status || ''))
  form.housing_status = String(pickValue(pending, 'housing_status', data.housing_status || ''))
  form.car_status = String(pickValue(pending, 'car_status', data.car_status || ''))
  form.bio = String(pickValue(pending, 'bio', data.bio || ''))
  form.avatar_url = String(pickValue(pending, 'avatar_url', data.avatar_url || ''))
  const photos = pickValue(pending, 'photos', data.photos || [])
  form.photos = Array.isArray(photos) ? photos.map((item) => String(item)) : []
  form.pref_age_min = String(pickValue(pending, 'pref_age_min', data.pref_age_min || 25))
  form.pref_age_max = String(pickValue(pending, 'pref_age_max', data.pref_age_max || 35))
  form.pref_height_min = Number(pickValue(pending, 'pref_height_min', data.pref_height_min || 160))
  form.pref_city = String(pickValue(pending, 'pref_city', data.pref_city || ''))
  form.pref_education = String(pickValue(pending, 'pref_education', data.pref_education || ''))
  form.pref_desc = String(pickValue(pending, 'pref_desc', data.pref_desc || ''))
}

async function chooseImages(count: number) {
  const chosen: any = await new Promise((resolve) => {
    uni.chooseImage({ count, sizeType: ['compressed'], success: resolve, fail: () => resolve(null) })
  })
  return (chosen && chosen.tempFilePaths) || []
}

async function pickAvatar() {
  const paths = await chooseImages(1)
  if (!paths.length) return
  uni.showLoading({ title: '上传中', mask: true })
  try {
    const uploaded = await uploadPublicImage(paths[0], 'avatars')
    form.avatar_url = uploaded.url
  } catch (err) {
    /* 请求层提示 */
  } finally {
    uni.hideLoading()
  }
}

async function pickPhotos() {
  const remain = 9 - form.photos.length
  const paths = await chooseImages(remain)
  if (!paths.length) return
  uni.showLoading({ title: '上传中', mask: true })
  try {
    for (let i = 0; i < paths.length; i += 1) {
      const uploaded = await uploadPublicImage(paths[i], 'photos')
      form.photos.push(uploaded.url)
    }
  } catch (err) {
    /* 请求层提示 */
  } finally {
    uni.hideLoading()
  }
}

async function save() {
  if (form.gender !== 'male' && form.gender !== 'female') return notify('请选择性别')
  if (!form.nickname.trim() || !form.birth_year || !form.height_cm || !form.city.trim()) return notify('请完善基础必填资料')
  if (!form.education || !form.income_range || !form.bio.trim()) return notify('请填写学历、年薪和自我介绍')
  if (!form.avatar_url || !form.photos.length) return notify('请上传头像和至少 1 张生活照')
  const ageMin = Number(form.pref_age_min)
  const ageMax = Number(form.pref_age_max)
  if (!ageMin || !ageMax || ageMin > ageMax || !form.pref_height_min || !form.pref_city.trim() || !form.pref_education || !form.pref_desc.trim()) {
    notify('请完善择偶标准')
    return
  }
  saving.value = true
  try {
    profile.value = await updateMyProfile({
      nickname: form.nickname.trim(),
      gender: form.gender,
      birth_year: form.birth_year,
      height_cm: form.height_cm,
      city: form.city.trim(),
      district: form.district.trim(),
      education: form.education,
      occupation: form.occupation.trim(),
      income_range: form.income_range,
      marital_status: form.marital_status,
      housing_status: form.housing_status,
      car_status: form.car_status,
      bio: form.bio.trim(),
      avatar_url: form.avatar_url,
      photos: form.photos,
      pref_age_min: ageMin,
      pref_age_max: ageMax,
      pref_height_min: Number(form.pref_height_min),
      pref_city: form.pref_city.trim(),
      pref_education: form.pref_education,
      pref_desc: form.pref_desc.trim(),
    })
    await store.refreshMe()
    notify(profile.value && profile.value.profile_audit_status === 'approved' ? '修改已提交待审' : '资料已提交审核')
    uni.navigateBack()
  } catch (err) {
    /* 请求层提示 */
  } finally {
    saving.value = false
  }
}

onLoad(async () => {
  if (!requireLogin('/pages/profile/edit')) return
  try {
    fill(await getMyProfile())
  } catch (err) {
    /* 请求层提示 */
  }
})
</script>

<style scoped>
.avatar-row {
  display: flex;
  align-items: center;
  margin: 16rpx 0;
}

.avatar-row .link {
  margin-left: 20rpx;
}

.photos {
  display: flex;
  flex-wrap: wrap;
}

.photo {
  position: relative;
  width: 200rpx;
  height: 200rpx;
  margin: 0 16rpx 16rpx 0;
  border-radius: 20rpx;
  overflow: hidden;
  background: #fff1ea;
}

.photo image,
.add {
  width: 100%;
  height: 100%;
}

.add {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #e11d48;
  font-size: 56rpx;
}

.remove {
  position: absolute;
  top: 0;
  right: 0;
  width: 40rpx;
  height: 40rpx;
  color: #fff;
  background: rgba(0, 0, 0, 0.45);
  text-align: center;
  line-height: 40rpx;
}

.top {
  margin-top: 12rpx;
}

.half {
  width: 48%;
}
</style>
