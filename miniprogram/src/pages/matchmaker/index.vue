<template>
  <view class="screen">
    <view v-if="!store.isLoggedIn" class="card">
      <EmptyState
        :title="store.auditMode ? '登录后了解同城婚恋顾问' : '登录后成为热心红娘'"
        desc="推广、客户与服务进度会显示在这里"
        action="去登录"
        @action="goLogin('/pages/matchmaker/index')"
      />
    </view>
    <view v-else-if="loading" class="empty"><text class="muted">加载中…</text></view>
    <template v-else-if="!me || !me.applied || me.status === 'none'">
      <view class="card hero">
        <text class="kicker">{{ store.auditMode ? '同城婚恋顾问' : '热心红娘招募' }}</text>
        <text class="h1">{{ store.auditMode ? '陪伴式同城婚恋服务' : '邀请好友，按月阶梯获得回报' }}</text>
        <text class="muted desc">{{ store.auditMode ? auditCopy : normalCopy }}</text>
      </view>
      <view v-if="!store.auditMode" class="card">
        <text class="h2">本月阶梯 10%–30%</text>
        <text class="muted desc">按上月有效销售额确定本月固定提成，保护期 {{ protectDays }} 天，冻结 {{ freezeDays }} 天。</text>
        <view v-for="tier in tiers" :key="tier.code" class="tier">
          <view>
            <text class="name">{{ tier.code }} · {{ tier.rate }}</text>
            <text class="meta">{{ tier.range }} · {{ tier.desc }}</text>
          </view>
        </view>
      </view>
      <view class="card">
        <text class="h2">{{ store.auditMode ? '申请成为顾问' : '申请入驻' }}</text>
        <ApplyForm :form="form" :submitting="submitting" @submit="submitApply" />
      </view>
    </template>
    <template v-else-if="me.status === 'pending'">
      <view class="card">
        <text class="kicker">审核中</text>
        <text class="h1">入驻申请已提交</text>
        <text class="muted desc">平台审核通过后，会为你开通专属邀请码与推广工具。</text>
        <text class="meta">{{ me.real_name }} · {{ me.city }} · {{ me.wechat_id }}</text>
      </view>
    </template>
    <template v-else-if="me.status === 'rejected'">
      <view class="banner-warn">未通过{{ me.audit_remark ? '：' + me.audit_remark : '' }}，可修改后重新提交。</view>
      <view class="card">
        <text class="h2">重新提交</text>
        <ApplyForm :form="form" :submitting="submitting" @submit="submitApply" />
      </view>
    </template>
    <template v-else>
      <view class="card">
        <view class="between">
          <view>
            <text class="kicker">{{ me.level_name || '热心红娘' }}</text>
            <text class="h1">{{ me.real_name || '我的红娘中心' }}</text>
          </view>
          <text v-if="!store.auditMode" class="tag-gold">{{ ratePercent(me.commission_rate) }}</text>
        </view>
        <text class="meta">邀请码 {{ me.invite_code }} · {{ me.city }}</text>
        <view v-if="!store.auditMode" class="progress-block">
          <view class="between">
            <text>本月有效销售额 ¥{{ money(me.current_month_sales) }}</text>
            <text class="muted">{{ me.reached_top_tier ? '已达最高档' : '冲档 ' + progress + '%' }}</text>
          </view>
          <view class="progress"><view class="progress-in" :style="{ width: progress + '%' }" /></view>
          <text v-if="!me.reached_top_tier" class="meta">
            下一档 {{ me.next_tier_code || '' }} 目标 ¥{{ money(me.next_tier_target_amount) }}，提成 {{ ratePercent(me.next_tier_rate) }}
          </text>
        </view>
        <text v-else class="muted desc">{{ auditCopy }}</text>
      </view>

      <view v-if="!store.auditMode && me.summary" class="card">
        <view class="stats">
          <view class="stat"><text class="stat-num">{{ money(me.summary.total_earned) }}</text><text class="stat-label">累计</text></view>
          <view class="stat"><text class="stat-num">{{ money(me.summary.frozen_amount) }}</text><text class="stat-label">冻结</text></view>
          <view class="stat"><text class="stat-num">{{ money(me.summary.withdrawable_amount) }}</text><text class="stat-label">可提现</text></view>
          <view class="stat"><text class="stat-num">{{ money(me.summary.withdrawn_amount) }}</text><text class="stat-label">已提现</text></view>
        </view>
      </view>

      <view class="seg">
        <view v-for="item in segments" :key="item.key" class="seg-item" :class="{ on: section === item.key }" @click="switchSection(item.key)">
          {{ item.label }}
        </view>
      </view>

      <view v-if="section === 'promo'" class="card">
        <text class="h2">推广工具</text>
        <image v-if="promo && promo.qrcode_data_url" class="qr" :src="promo.qrcode_data_url" mode="aspectFit" show-menu-by-longpress />
        <text class="muted center">长按二维码保存，微信扫码</text>
        <view class="menu" @click="copy(promo && promo.h5_link)"><text>复制 H5 推广链接</text><text class="arrow">›</text></view>
        <view class="menu" @click="copy(promo && promo.miniprogram_path)"><text>复制小程序路径</text><text class="arrow">›</text></view>
        <view class="menu" @click="copy(me.invite_code)"><text>复制邀请码 {{ me.invite_code }}</text><text class="arrow">›</text></view>
        <button v-if="mp" class="btn btn-primary btn-block" open-type="share" hover-class="btn-hover">分享给好友</button>
        <text class="meta break">{{ promo && promo.h5_link }}</text>
      </view>

      <view v-else-if="section === 'clients'">
        <view v-if="!clients.length" class="card"><EmptyState title="还没有客户" desc="分享邀请码或落地页后，绑定成功的用户会出现在这里" /></view>
        <view v-for="item in clients" :key="item.user_id" class="card">
          <view class="between">
            <text class="name">{{ item.nickname }}</text>
            <text class="tag-soft">{{ protectText(item.protect_status) }}</text>
          </view>
          <text class="meta">{{ genderText(item.gender) }} · {{ item.city || '城市未填' }} · {{ channelLabel(item.channel) }}</text>
          <text class="meta">保护期至 {{ formatDate(item.expire_at) || '—' }}</text>
          <view class="wrap">
            <text v-if="item.is_realname_verified" class="tag-rose">已实名</text>
            <text v-if="item.is_vip" class="tag-gold">VIP</text>
          </view>
        </view>
      </view>

      <view v-else-if="section === 'ledger'">
        <view v-if="!ledgers.length" class="card"><EmptyState title="还没有奖金" desc="客户购买会员或次卡后，会生成冻结中的佣金" /></view>
        <view v-for="item in ledgers" :key="item.id" class="card">
          <view class="between">
            <text>{{ item.order_type === 'vip' ? '会员订单' : '牵线次卡' }}</text>
            <text class="link">+¥{{ money(item.commission_amount) }}</text>
          </view>
          <text class="meta">订单 ¥{{ money(item.order_amount) }} · {{ ratePercent(item.commission_rate) }} · {{ ledgerStatusText(item.status) }}</text>
          <text class="meta">冻结至 {{ formatTime(item.freeze_until) }}</text>
        </view>
      </view>

      <view v-else-if="section === 'withdraw'">
        <view class="card">
          <text class="h2">可提现 ¥{{ money(me.summary && me.summary.withdrawable_amount) }}</text>
          <text class="muted desc">最低提现 ¥{{ money(minAmount) }}，支持微信或支付宝，需填写账号或上传收款码。</text>
          <button class="btn btn-gold btn-block" hover-class="btn-hover" @click="withdrawOpen = true">申请提现</button>
        </view>
        <view v-for="item in withdrawRows" :key="item.id" class="card">
          <view class="between">
            <text>¥{{ money(item.amount) }} · {{ channelLabel(item.channel) }}</text>
            <text class="tag-soft">{{ withdrawStatusText(item.status) }}</text>
          </view>
          <text class="meta">{{ item.account_info }}</text>
          <text class="meta">{{ formatTime(item.created_at) }}{{ item.audit_remark ? ' · ' + item.audit_remark : '' }}</text>
        </view>
      </view>

      <view v-else class="card">
        <text class="h2">{{ store.auditMode ? '服务说明' : '本月业绩' }}</text>
        <text class="muted desc">{{ store.auditMode ? auditCopy : '客户在保护期内购买会员或次卡，会计入本月有效销售额。佣金支付后冻结，期满未退款后可提现。' }}</text>
        <text class="meta">累计客户 {{ me.invitee_count || 0 }} 人</text>
      </view>
    </template>

    <Sheet :show="withdrawOpen" @close="withdrawOpen = false">
      <text class="h2">申请提现</text>
      <view class="field">
        <text class="label">金额</text>
        <input v-model="withdrawAmount" class="input" type="digit" placeholder="最低金额见配置" placeholder-class="ph" />
      </view>
      <view class="chips">
        <text class="chip" :class="{ on: withdrawChannel === 'wechat' }" @click="withdrawChannel = 'wechat'">微信</text>
        <text class="chip" :class="{ on: withdrawChannel === 'alipay' }" @click="withdrawChannel = 'alipay'">支付宝</text>
      </view>
      <view class="field">
        <text class="label">收款账号</text>
        <input v-model="withdrawAccount" class="input" placeholder="微信号或支付宝账号" placeholder-class="ph" />
      </view>
      <button class="btn btn-line btn-block" hover-class="btn-hover" @click="uploadQr">{{ withdrawQr ? '已上传收款码' : '上传收款码（选填）' }}</button>
      <button class="btn btn-primary btn-block gap" hover-class="btn-hover" @click="submitWithdraw">提交申请</button>
    </Sheet>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onLoad, onPullDownRefresh, onShareAppMessage, onShow } from '@dcloudio/uni-app'
import {
  applyMatchmaker,
  commissions,
  createWithdrawal,
  invitees,
  matchmakerMe,
  promoTools,
  withdrawals,
} from '@/api'
import EmptyState from '@/components/EmptyState.vue'
import Sheet from '@/components/Sheet.vue'
import ApplyForm from '@/components/ApplyForm.vue'
import { COMMISSION_TIERS } from '@/constants/options'
import { useAppStore } from '@/stores/app'
import type { CommissionItem, Invitee, MatchmakerMe, PromoTools, WithdrawalItem } from '@/types/models'
import { isMpWeixin } from '@/utils/env'
import { copyText, notify } from '@/utils/feedback'
import {
  channelLabel,
  formatDate,
  formatTime,
  genderText,
  ledgerStatusText,
  money,
  protectText,
  ratePercent,
  withdrawStatusText,
} from '@/utils/format'
import { goLogin } from '@/utils/nav'
import { uploadPublicImage } from '@/utils/request'

const store = useAppStore()
const tiers = COMMISSION_TIERS
const auditCopy = '喜+喜同城婚恋顾问为单身用户提供资料完善建议、沟通方式指导与线下见面协助。服务内容以平台公示为准，用于提供真实、合规的同城婚恋服务。'
const normalCopy = '成为热心红娘后可获得专属邀请码。邀请用户在保护期内购买会员或牵线次卡，按上月业绩享受本月 10%–30% 阶梯提成。'
const loading = ref(true)
const submitting = ref(false)
const me = ref<MatchmakerMe | null>(null)
const promo = ref<PromoTools | null>(null)
const clients = ref<Invitee[]>([])
const ledgers = ref<CommissionItem[]>([])
const withdrawRows = ref<WithdrawalItem[]>([])
const section = ref('overview')
const mp = ref(false)
const withdrawOpen = ref(false)
const withdrawAmount = ref('')
const withdrawChannel = ref<'wechat' | 'alipay'>('wechat')
const withdrawAccount = ref('')
const withdrawQr = ref('')
const form = reactive({ real_name: '', wechat_id: '', city: '', intro: '' })

const protectDays = computed(() => (store.publicConfig && store.publicConfig.invite_protect_days) || 90)
const freezeDays = computed(() => (store.publicConfig && store.publicConfig.commission_freeze_days) || 7)
const minAmount = computed(() => Number((store.publicConfig && store.publicConfig.min_withdrawal_amount) || 50))
const progress = computed(() => Math.max(0, Math.min(100, Number((me.value && me.value.progress_percent) || 0))))
const segments = computed(() => {
  if (store.auditMode) {
    return [
      { key: 'overview', label: '服务' },
      { key: 'promo', label: '推广' },
      { key: 'clients', label: '客户' },
    ]
  }
  return [
    { key: 'overview', label: '业绩' },
    { key: 'promo', label: '推广' },
    { key: 'clients', label: '客户' },
    { key: 'ledger', label: '奖金' },
    { key: 'withdraw', label: '提现' },
  ]
})

function copy(value?: string | null) {
  if (!value) {
    notify('内容还在准备中')
    return
  }
  copyText(value)
}

function fillForm() {
  if (!me.value) return
  form.real_name = me.value.real_name || ''
  form.wechat_id = me.value.wechat_id || ''
  form.city = me.value.city || ''
  form.intro = me.value.intro || ''
}

async function loadMe() {
  if (!store.token) {
    loading.value = false
    uni.stopPullDownRefresh()
    return
  }
  if (!store.publicConfig) await store.loadConfig()
  try {
    me.value = await matchmakerMe()
    fillForm()
    if (me.value.status === 'approved') await loadSection(section.value)
  } catch (err) {
    /* 请求层提示 */
  } finally {
    loading.value = false
    uni.stopPullDownRefresh()
  }
}

async function loadSection(key: string) {
  if (!me.value || me.value.status !== 'approved') return
  if (key === 'promo' && !promo.value) promo.value = await promoTools()
  if (key === 'clients') clients.value = (await invitees()).items || []
  if (key === 'ledger') ledgers.value = (await commissions()).items || []
  if (key === 'withdraw') withdrawRows.value = (await withdrawals()).items || []
}

async function switchSection(key: string) {
  section.value = key
  try {
    await loadSection(key)
  } catch (err) {
    /* 请求层提示 */
  }
}

async function submitApply() {
  if (form.real_name.trim().length < 2 || form.wechat_id.trim().length < 2 || form.city.trim().length < 2) {
    notify('请完整填写姓名、微信号和城市')
    return
  }
  submitting.value = true
  try {
    me.value = await applyMatchmaker({
      real_name: form.real_name.trim(),
      wechat_id: form.wechat_id.trim(),
      city: form.city.trim(),
      intro: form.intro.trim(),
    })
    notify('申请已提交')
    await loadMe()
  } catch (err) {
    /* 请求层提示 */
  } finally {
    submitting.value = false
  }
}

async function uploadQr() {
  const chosen: any = await new Promise((resolve) => {
    uni.chooseImage({ count: 1, sizeType: ['compressed'], success: resolve, fail: () => resolve(null) })
  })
  const path = chosen && chosen.tempFilePaths && chosen.tempFilePaths[0]
  if (!path) return
  try {
    uni.showLoading({ title: '上传中', mask: true })
    const uploaded = await uploadPublicImage(path, 'photos')
    withdrawQr.value = uploaded.url
    notify('收款码已上传')
  } catch (err) {
    /* 请求层提示 */
  } finally {
    uni.hideLoading()
  }
}

async function submitWithdraw() {
  const amount = Number(withdrawAmount.value)
  if (!Number.isFinite(amount) || amount < minAmount.value) {
    notify(`最低提现金额为 ¥${money(minAmount.value)}`)
    return
  }
  if (withdrawAccount.value.trim().length < 2) {
    notify('请填写收款账号')
    return
  }
  try {
    await createWithdrawal({
      amount,
      channel: withdrawChannel.value,
      account_info: withdrawAccount.value.trim(),
      receive_qr_url: withdrawQr.value,
    })
    withdrawOpen.value = false
    notify('提现申请已提交')
    await loadMe()
    withdrawRows.value = (await withdrawals()).items || []
  } catch (err) {
    /* 请求层提示 */
  }
}

onShareAppMessage(() => ({
  title: '喜+喜 · 真实实名，同城严肃婚恋',
  path: (promo.value && promo.value.miniprogram_path) || 'pages/discovery/index',
}))

onLoad(() => {
  mp.value = isMpWeixin()
  if (mp.value) uni.showShareMenu({})
})
onShow(() => loadMe())
onPullDownRefresh(() => {
  promo.value = null
  loadMe()
})
</script>

<style scoped>
.desc {
  display: block;
  margin-top: 12rpx;
}

.tier {
  padding: 16rpx 0;
  border-top: 1rpx solid rgba(225, 29, 72, 0.06);
}

.name {
  font-weight: 650;
}

.qr {
  display: block;
  width: 360rpx;
  height: 360rpx;
  margin: 20rpx auto;
}

.center {
  display: block;
  text-align: center;
}

.break {
  word-break: break-all;
}

.gap {
  margin-top: 16rpx;
}

.progress-block {
  margin-top: 16rpx;
}
</style>
