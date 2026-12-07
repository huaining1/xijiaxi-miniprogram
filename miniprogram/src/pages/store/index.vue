<template>
  <view class="screen">
    <view class="seg">
      <view class="seg-item" :class="{ on: tab === 'vip' }" @click="tab = 'vip'">会员</view>
      <view class="seg-item" :class="{ on: tab === 'pack' }" @click="tab = 'pack'">牵线次卡</view>
      <view class="seg-item" :class="{ on: tab === 'orders' }" @click="tab = 'orders'">我的订单</view>
    </view>

    <view v-if="tab !== 'orders'">
      <view v-for="plan in currentPlans" :key="plan.id" class="card plan">
        <view class="between">
          <text class="h2">{{ plan.name }}</text>
          <text v-if="plan.vip_level >= 2" class="tag-gold">SVIP</text>
          <text v-else-if="plan.plan_type === 'vip'" class="tag-gold">VIP</text>
        </view>
        <view class="price-row">
          <text class="price">¥{{ money(plan.price) }}</text>
          <text v-if="plan.original_price > plan.price" class="origin">¥{{ money(plan.original_price) }}</text>
        </view>
        <text class="meta">
          {{ plan.plan_type === 'vip' ? plan.duration_days + ' 天 · 每日 ' + plan.daily_match_limit + ' 次牵线' : plan.pack_count + ' 次 · ' + plan.duration_days + ' 天有效' }}
        </text>
        <text v-for="benefit in plan.benefits" :key="benefit" class="meta">· {{ benefit }}</text>
        <button class="btn btn-primary btn-block buy" hover-class="btn-hover" @click="buy(plan)">立即开通</button>
      </view>
      <view v-if="!currentPlans.length" class="card"><EmptyState title="暂无在售商品" desc="请稍后再来" /></view>
    </view>

    <view v-else>
      <view v-if="!orders.length" class="card"><EmptyState title="还没有订单" desc="开通会员或购买次卡后，订单会出现在这里" /></view>
      <view v-for="order in orders" :key="order.order_no" class="card">
        <view class="between">
          <text class="name">{{ order.plan_name }}</text>
          <text class="tag-soft">{{ orderStatusText(order.status) }}</text>
        </view>
        <text class="meta">¥{{ money(order.amount) }} · {{ order.order_no }}</text>
        <text class="meta">{{ formatTime(order.created_at) }}</text>
        <button
          v-if="order.status === 'pending' && mockEnabled"
          class="btn btn-gold btn-block buy"
          hover-class="btn-hover"
          @click="pay(order.order_no)"
        >沙箱模拟支付</button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { createOrder, mockPay, storeOrders, storePlans } from '@/api'
import EmptyState from '@/components/EmptyState.vue'
import { useAppStore } from '@/stores/app'
import type { StoreOrder, StorePlan } from '@/types/models'
import { confirm, notify } from '@/utils/feedback'
import { formatTime, money, orderStatusText } from '@/utils/format'
import { requireLogin } from '@/utils/nav'

const store = useAppStore()
const tab = ref<'vip' | 'pack' | 'orders'>('vip')
const plans = ref<StorePlan[]>([])
const orders = ref<StoreOrder[]>([])
const mockEnabled = computed(() => !store.publicConfig || store.publicConfig.mock_external_services !== false)
const currentPlans = computed(() => plans.value.filter((item) => (tab.value === 'pack' ? item.plan_type === 'match_pack' : item.plan_type === 'vip')))

async function load() {
  if (!store.publicConfig) await store.loadConfig()
  try {
    const [planRes, orderRes] = await Promise.all([storePlans(), storeOrders()])
    plans.value = planRes.items || []
    orders.value = orderRes.items || []
  } catch (err) {
    /* 请求层提示 */
  }
}

async function pay(orderNo: string) {
  try {
    uni.showLoading({ title: '支付中', mask: true })
    const result = await mockPay(orderNo)
    uni.hideLoading()
    notify(result.order_type === 'vip' ? '会员已开通' : '次卡已到账')
    await store.refreshMe()
    await load()
  } catch (err) {
    uni.hideLoading()
  }
}

async function buy(plan: StorePlan) {
  const ok = await confirm(`确认购买「${plan.name}」？需支付 ¥${money(plan.price)}`, '确认订单')
  if (!ok) return
  try {
    const channel = mockEnabled.value ? 'mock' : 'wechat'
    const order = await createOrder(plan.id, channel)
    if (order.mock_pay_enabled) {
      await pay(order.order_no)
      return
    }
    notify('订单已创建，请在微信内完成支付')
    tab.value = 'orders'
    await load()
  } catch (err) {
    /* 请求层提示 */
  }
}

onShow(() => {
  if (!requireLogin('/pages/store/index')) return
  load()
})
</script>

<style scoped>
.plan .price-row {
  display: flex;
  align-items: baseline;
  margin-top: 8rpx;
}

.price {
  color: #e11d48;
  font-size: 48rpx;
  font-weight: 700;
}

.origin {
  margin-left: 12rpx;
  color: #b7a29c;
  font-size: 24rpx;
  text-decoration: line-through;
}

.buy {
  margin-top: 18rpx;
}

.name {
  font-weight: 650;
}
</style>
