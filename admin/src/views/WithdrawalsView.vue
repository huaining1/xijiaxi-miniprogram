<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import MediaThumb from '@/components/MediaThumb.vue'
import StatusTag from '@/components/StatusTag.vue'
import { listWithdrawals, reviewWithdrawal, settleFrozenCommissions } from '@/api/admin'
import { notifyError } from '@/api/http'
import type { WithdrawalItem } from '@/api/types'
import { refreshBadges } from '@/stores/badges'
import { channelLabel, formatDateTime, formatMoney, mediaUrl } from '@/utils/format'

const status = ref('pending')
const keyword = ref('')
const loading = ref(false)
const saving = ref(false)
const settling = ref(false)
const items = ref<WithdrawalItem[]>([])
const visible = ref(false)
const current = ref<WithdrawalItem | null>(null)
const action = ref<'approved' | 'paid' | 'rejected'>('approved')
const remark = ref('')
const proof = ref('')

const filtered = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  if (!query) return items.value
  return items.value.filter((row) =>
    [row.withdraw_no, row.matchmaker_name, row.matchmaker_id, row.account_info].join(' ').toLowerCase().includes(query),
  )
})

const canReview = computed(() => current.value && current.value.status !== 'paid' && current.value.status !== 'rejected')

async function load() {
  loading.value = true
  try {
    items.value = await listWithdrawals(status.value)
  } catch (error) {
    notifyError(error, '提现列表加载失败')
  } finally {
    loading.value = false
  }
}

function openReview(row: WithdrawalItem) {
  current.value = row
  action.value = row.status === 'approved' ? 'paid' : 'approved'
  remark.value = ''
  proof.value = row.payout_proof_url || ''
  visible.value = true
}

async function settleAll() {
  try {
    await ElMessageBox.confirm(
      '将把所有仍处于冻结中的分佣立即改为可提现，不再等待冻结天数。请先确认没有仍在退款处理中的订单。',
      '解冻全部冻结佣金',
      { type: 'warning', confirmButtonText: '确认解冻' },
    )
  } catch {
    return
  }
  settling.value = true
  try {
    const result = await settleFrozenCommissions()
    ElMessage.success(`已解冻 ${result.settled_count} 笔冻结佣金`)
  } catch (error) {
    notifyError(error, '解冻佣金失败')
  } finally {
    settling.value = false
  }
}

async function submit() {
  if (!current.value || !canReview.value || saving.value) return
  const text = remark.value.trim()
  const proofUrl = proof.value.trim()
  if (action.value === 'rejected' && !text) {
    ElMessage.warning('驳回时请填写原因，金额会退回可提现余额')
    return
  }
  if (action.value === 'paid' && !proofUrl) {
    ElMessage.warning('确认打款时请登记凭证链接或凭证编号')
    return
  }
  const title =
    action.value === 'approved' ? '标记为待打款？' : action.value === 'paid' ? '确认已经完成打款？' : '驳回并退回余额？'
  try {
    await ElMessageBox.confirm(title, '提现审核', { type: action.value === 'rejected' ? 'warning' : 'success' })
  } catch {
    return
  }
  saving.value = true
  try {
    await reviewWithdrawal(current.value.id, {
      action: action.value,
      remark: text,
      payout_proof_url: proofUrl,
    })
    ElMessage.success('提现状态已更新')
    visible.value = false
    await load()
    void refreshBadges().catch(() => undefined)
  } catch (error) {
    notifyError(error, '提现审核失败')
  } finally {
    saving.value = false
  }
}

watch(status, () => {
  void load()
})

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <p class="lead">提现申请会立刻占用可提现余额。驳回后释放占用；确认打款时登记转账凭证。</p>
      <el-button type="warning" plain :loading="settling" @click="settleAll">解冻全部冻结佣金</el-button>
    </div>
    <div class="panel" v-loading="loading">
      <div class="toolbar">
        <el-radio-group v-model="status">
          <el-radio-button value="pending">待审核</el-radio-button>
          <el-radio-button value="approved">待打款</el-radio-button>
          <el-radio-button value="paid">已打款</el-radio-button>
          <el-radio-button value="rejected">已驳回</el-radio-button>
          <el-radio-button value="all">全部</el-radio-button>
        </el-radio-group>
        <el-input v-model="keyword" clearable placeholder="搜索单号 / 红娘 / 账号" style="width: 240px" />
      </div>
      <p class="panel-note">接口最多返回最近 100 条。</p>
      <el-table :data="filtered" stripe>
        <el-table-column prop="withdraw_no" label="提现单号" min-width="170" />
        <el-table-column label="红娘" min-width="140">
          <template #default="{ row }">{{ row.matchmaker_name }} · #{{ row.matchmaker_id }}</template>
        </el-table-column>
        <el-table-column label="金额" width="110">
          <template #default="{ row }">{{ formatMoney(row.amount) }}</template>
        </el-table-column>
        <el-table-column label="渠道" width="90">
          <template #default="{ row }">{{ channelLabel(row.channel) }}</template>
        </el-table-column>
        <el-table-column prop="account_info" label="收款账号" min-width="160" show-overflow-tooltip />
        <el-table-column label="状态" width="110">
          <template #default="{ row }"><StatusTag :status="row.status" domain="withdrawal" /></template>
        </el-table-column>
        <el-table-column label="申请时间" min-width="150">
          <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openReview(row)">{{ row.status === 'paid' || row.status === 'rejected' ? '查看' : '处理' }}</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="当前筛选下没有提现单" />
        </template>
      </el-table>
    </div>

    <el-dialog v-model="visible" title="提现审核与打款" width="680px" :close-on-click-modal="false">
      <div v-if="current" class="stack">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="单号">{{ current.withdraw_no }}</el-descriptions-item>
          <el-descriptions-item label="金额">{{ formatMoney(current.amount) }}</el-descriptions-item>
          <el-descriptions-item label="红娘">{{ current.matchmaker_name }}</el-descriptions-item>
          <el-descriptions-item label="渠道">{{ channelLabel(current.channel) }}</el-descriptions-item>
          <el-descriptions-item label="收款账号" :span="2">{{ current.account_info }}</el-descriptions-item>
          <el-descriptions-item label="状态"><StatusTag :status="current.status" domain="withdrawal" /></el-descriptions-item>
          <el-descriptions-item label="打款时间">{{ formatDateTime(current.paid_at) }}</el-descriptions-item>
          <el-descriptions-item label="历史备注" :span="2">{{ current.audit_remark || '—' }}</el-descriptions-item>
        </el-descriptions>
        <div>
          <p class="lead">收款码</p>
          <MediaThumb :url="current.receive_qr_url" :size="120" />
        </div>
        <template v-if="canReview">
          <el-radio-group v-model="action">
            <el-radio v-if="current.status === 'pending'" value="approved">通过，待打款</el-radio>
            <el-radio value="paid">确认已打款</el-radio>
            <el-radio value="rejected">驳回并退回余额</el-radio>
          </el-radio-group>
          <el-input v-model="proof" maxlength="255" show-word-limit placeholder="打款凭证链接或凭证编号，确认打款时必填" />
          <el-input v-model="remark" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="审核备注" />
        </template>
        <p v-else-if="current.payout_proof_url" class="lead">
          已登记凭证：
          <a :href="mediaUrl(current.payout_proof_url)" target="_blank" rel="noopener noreferrer">{{ current.payout_proof_url }}</a>
        </p>
      </div>
      <template #footer>
        <el-button @click="visible = false">关闭</el-button>
        <el-button v-if="canReview" type="primary" :loading="saving" @click="submit">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>
