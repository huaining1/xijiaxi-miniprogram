<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { badgeState, refreshBadges } from '@/stores/badges'
import { formatMoney } from '@/utils/format'

const refreshing = ref(false)

const metrics = computed(() => [
  { label: '注册用户', value: String(badgeState.total_users), hint: '角色为普通用户的账号' },
  { label: 'WebSocket 在线', value: String(badgeState.online_ws_users), hint: '当前自建聊天通道连接数' },
  { label: '总营收', value: formatMoney(badgeState.total_revenue), hint: '已支付的 VIP 与次卡实付' },
  { label: 'VIP 营收', value: formatMoney(badgeState.total_vip_revenue), hint: '时间制会员已支付金额' },
  { label: '次卡营收', value: formatMoney(badgeState.total_pack_revenue), hint: '牵线次卡已支付金额' },
  { label: '累计分佣', value: formatMoney(badgeState.total_commission), hint: '未撤销的红娘提成合计' },
])

const todos = computed(() => [
  { label: '资料待审', count: badgeState.pending_profiles, to: '/audits/profiles', hint: '首次提交与修改快照' },
  { label: '实名待审', count: badgeState.pending_realnames, to: '/audits/realnames', hint: '证件照仅鉴权预览' },
  {
    label: '红娘待审',
    count: badgeState.pending_matchmakers,
    to: '/matchmakers',
    hint: `已入驻 ${badgeState.approved_matchmakers} 人`,
  },
  { label: '提现待审', count: badgeState.pending_withdrawals, to: '/withdrawals', hint: '审核后人工打款' },
  { label: '举报待处理', count: badgeState.pending_reports, to: '/reports', hint: '可同时封禁账号' },
])

async function reload() {
  refreshing.value = true
  try {
    await refreshBadges()
    ElMessage.success('看板已更新')
  } catch {
    if (badgeState.error) ElMessage.error(badgeState.error)
  } finally {
    refreshing.value = false
  }
}
</script>

<template>
  <div class="page" v-loading="badgeState.loading && !badgeState.ready">
    <div class="page-head">
      <p class="lead">汇总用户、在线连接、营收和分佣，待办数字来自审核队列。</p>
      <el-button type="primary" plain :loading="refreshing" @click="reload">刷新看板</el-button>
    </div>
    <el-alert v-if="badgeState.error" :title="badgeState.error" type="error" show-icon :closable="false" />
    <div class="metric-grid">
      <article v-for="item in metrics" :key="item.label" class="metric">
        <div class="label">{{ item.label }}</div>
        <div class="value">{{ item.value }}</div>
        <div class="hint">{{ item.hint }}</div>
      </article>
    </div>
    <h2 class="section-title">待办入口</h2>
    <div class="todo-grid">
      <router-link v-for="item in todos" :key="item.to" class="todo" :to="item.to">
        <span>{{ item.label }}</span>
        <strong>{{ item.count }}</strong>
        <small>{{ item.hint }}</small>
      </router-link>
    </div>
  </div>
</template>
