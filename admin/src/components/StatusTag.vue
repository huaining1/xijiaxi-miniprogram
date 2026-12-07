<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    status: string
    domain?: 'audit' | 'order' | 'withdrawal' | 'report' | 'account'
  }>(),
  { domain: 'audit' },
)

type TagType = 'primary' | 'success' | 'warning' | 'info' | 'danger'

const tables: Record<string, Record<string, { label: string; type: TagType }>> = {
  audit: {
    pending: { label: '待审核', type: 'warning' },
    approved: { label: '已通过', type: 'success' },
    rejected: { label: '已驳回', type: 'danger' },
  },
  order: {
    pending: { label: '待支付', type: 'warning' },
    paid: { label: '已支付', type: 'success' },
    refunded: { label: '已退款', type: 'info' },
  },
  withdrawal: {
    pending: { label: '待审核', type: 'warning' },
    approved: { label: '待打款', type: 'primary' },
    paid: { label: '已打款', type: 'success' },
    rejected: { label: '已驳回', type: 'danger' },
  },
  report: {
    pending: { label: '待处理', type: 'warning' },
    resolved: { label: '已处置', type: 'success' },
    dismissed: { label: '已驳回', type: 'info' },
  },
  account: {
    active: { label: '正常', type: 'success' },
    banned: { label: '已封禁', type: 'danger' },
    deactivated: { label: '已注销', type: 'info' },
  },
}

const view = computed(() => {
  const table = tables[props.domain] || tables.audit
  return table?.[props.status] || { label: props.status || '—', type: 'info' as TagType }
})
</script>

<template>
  <el-tag :type="view.type" effect="light" round>{{ view.label }}</el-tag>
</template>
