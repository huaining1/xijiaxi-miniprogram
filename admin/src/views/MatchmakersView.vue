<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import StatusTag from '@/components/StatusTag.vue'
import {
  listCommissionTiers,
  listMatchmakers,
  recalcMonthly,
  reviewMatchmaker,
  updateCommissionTier,
} from '@/api/admin'
import { notifyError } from '@/api/http'
import type { CommissionTier, MatchmakerItem, RecalcResult } from '@/api/types'
import { refreshBadges } from '@/stores/badges'
import {
  copyText,
  formatDateTime,
  formatMoney,
  formatRate,
  levelLabel,
  percentToRate,
  previousYearMonth,
  rateToPercent,
  tierRange,
} from '@/utils/format'

const tab = ref('list')
const status = ref('pending')
const keyword = ref('')
const loading = ref(false)
const saving = ref(false)
const items = ref<MatchmakerItem[]>([])
const tiers = ref<CommissionTier[]>([])
const tierLoading = ref(false)

const reviewVisible = ref(false)
const current = ref<MatchmakerItem | null>(null)
const action = ref<'approved' | 'rejected'>('approved')
const level = ref(1)
const percent = ref(10)
const remark = ref('')

const recalcVisible = ref(false)
const yearMonth = ref(previousYearMonth())
const recalcResult = ref<RecalcResult | null>(null)

const tierVisible = ref(false)
const editingTier = ref<CommissionTier | null>(null)
const tierMin = ref(0)
const tierMax = ref(0)
const tierUnlimited = ref(false)
const tierPercent = ref(10)

const filtered = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  if (!query) return items.value
  return items.value.filter((row) =>
    [row.id, row.user_id, row.real_name, row.invite_code, row.city, row.wechat_id].join(' ').toLowerCase().includes(query),
  )
})

async function loadList() {
  loading.value = true
  try {
    items.value = await listMatchmakers(status.value)
  } catch (error) {
    notifyError(error, '红娘列表加载失败')
  } finally {
    loading.value = false
  }
}

async function loadTiers() {
  tierLoading.value = true
  try {
    tiers.value = await listCommissionTiers()
  } catch (error) {
    notifyError(error, '阶梯配置加载失败')
  } finally {
    tierLoading.value = false
  }
}

function openReview(row: MatchmakerItem) {
  current.value = row
  action.value = row.status === 'rejected' ? 'rejected' : 'approved'
  level.value = row.level >= 1 && row.level <= 3 ? row.level : 1
  const currentPercent = rateToPercent(row.commission_rate || 0.1)
  percent.value = Math.min(30, Math.max(10, currentPercent || 10))
  remark.value = ''
  reviewVisible.value = true
}

async function submitReview() {
  if (!current.value || saving.value) return
  const text = remark.value.trim()
  if (action.value === 'rejected' && !text) {
    ElMessage.warning('驳回时请填写原因')
    return
  }
  if (action.value === 'approved' && (percent.value < 10 || percent.value > 30)) {
    ElMessage.warning('通过时提成比例需在 10% 到 30%')
    return
  }
  try {
    await ElMessageBox.confirm(
      action.value === 'approved' ? '通过后会生成通知，并按所选等级和提成比例生效。' : '驳回后，申请人会收到未通过通知。',
      action.value === 'approved' ? '确认通过红娘入驻？' : '确认驳回红娘申请？',
      { type: action.value === 'approved' ? 'success' : 'warning' },
    )
  } catch {
    return
  }
  saving.value = true
  try {
    await reviewMatchmaker(current.value.id, {
      action: action.value,
      level: level.value,
      commission_rate: percentToRate(percent.value),
      remark: text,
    })
    ElMessage.success(action.value === 'approved' ? '红娘已通过' : '红娘申请已驳回')
    reviewVisible.value = false
    await loadList()
    void refreshBadges().catch(() => undefined)
  } catch (error) {
    notifyError(error, '红娘审核失败')
  } finally {
    saving.value = false
  }
}

function openRecalc() {
  yearMonth.value = previousYearMonth()
  recalcResult.value = null
  recalcVisible.value = true
}

async function submitRecalc() {
  if (!/^\d{4}-\d{2}$/.test(yearMonth.value)) {
    ElMessage.warning('请选择核算月份')
    return
  }
  saving.value = true
  try {
    recalcResult.value = await recalcMonthly(yearMonth.value)
    ElMessage.success(`已重算 ${recalcResult.value.year_month}`)
    await loadList()
  } catch (error) {
    notifyError(error, '月度业绩重算失败')
  } finally {
    saving.value = false
  }
}

function openTier(row: CommissionTier) {
  editingTier.value = row
  tierMin.value = row.min_amount
  tierUnlimited.value = row.max_amount === null
  tierMax.value = row.max_amount ?? row.min_amount
  tierPercent.value = rateToPercent(row.commission_rate)
  tierVisible.value = true
}

async function submitTier() {
  if (!editingTier.value || saving.value) return
  if (tierMin.value < 0 || tierPercent.value < 0 || tierPercent.value > 100) {
    ElMessage.warning('请检查销售额下限和提成比例')
    return
  }
  if (!tierUnlimited.value && tierMax.value < tierMin.value) {
    ElMessage.warning('销售额上限不能低于下限')
    return
  }
  saving.value = true
  try {
    await updateCommissionTier(editingTier.value.id, {
      min_amount: tierMin.value,
      max_amount: tierUnlimited.value ? null : tierMax.value,
      commission_rate: percentToRate(tierPercent.value),
    })
    ElMessage.success('阶梯比例已更新')
    tierVisible.value = false
    await loadTiers()
  } catch (error) {
    notifyError(error, '阶梯配置保存失败')
  } finally {
    saving.value = false
  }
}

async function copyCode(code: string) {
  try {
    await copyText(code)
    ElMessage.success('邀请码已复制')
  } catch (error) {
    notifyError(error, '复制失败')
  }
}

watch(status, () => {
  void loadList()
})

onMounted(() => {
  void loadList()
  void loadTiers()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <p class="lead">审核热心红娘入驻，并按上月有效销售额重算本月固定提成。阶梯比例可随时调整。</p>
      <el-button type="primary" @click="openRecalc">触发方案 B 月度业绩重算</el-button>
    </div>
    <el-tabs v-model="tab">
      <el-tab-pane label="红娘列表与审核" name="list">
        <div class="panel" v-loading="loading">
          <div class="toolbar">
            <el-radio-group v-model="status">
              <el-radio-button value="pending">待审核</el-radio-button>
              <el-radio-button value="approved">已通过</el-radio-button>
              <el-radio-button value="rejected">已驳回</el-radio-button>
              <el-radio-button value="all">全部</el-radio-button>
            </el-radio-group>
            <el-input v-model="keyword" clearable placeholder="搜索姓名 / 邀请码 / 城市" style="width: 240px" />
          </div>
          <p class="panel-note">接口最多返回最近 100 条。</p>
          <el-table :data="filtered" stripe>
            <el-table-column prop="id" label="红娘 ID" width="90" />
            <el-table-column prop="real_name" label="姓名" width="110" />
            <el-table-column label="邀请码" width="130">
              <template #default="{ row }">
                <el-button link type="primary" @click="copyCode(row.invite_code)">{{ row.invite_code }}</el-button>
              </template>
            </el-table-column>
            <el-table-column label="等级" width="160">
              <template #default="{ row }">{{ levelLabel(row.level) }}</template>
            </el-table-column>
            <el-table-column label="当前提成" width="100">
              <template #default="{ row }">{{ formatRate(row.commission_rate) }}</template>
            </el-table-column>
            <el-table-column prop="city" label="城市" width="100" />
            <el-table-column prop="wechat_id" label="微信号" min-width="120" show-overflow-tooltip />
            <el-table-column prop="invitee_count" label="邀请记录" width="100" />
            <el-table-column label="状态" width="110">
              <template #default="{ row }"><StatusTag :status="row.status" /></template>
            </el-table-column>
            <el-table-column label="申请时间" min-width="150">
              <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="90" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openReview(row)">审核</el-button>
              </template>
            </el-table-column>
            <template #empty>
              <el-empty description="当前筛选下没有红娘" />
            </template>
          </el-table>
        </div>
      </el-tab-pane>
      <el-tab-pane label="月度阶梯比例" name="tiers">
        <div class="panel" v-loading="tierLoading">
          <p class="panel-note">比例按上月有效销售额决定本月提成。最高档可不设销售额上限。</p>
          <el-table :data="tiers" stripe>
            <el-table-column prop="tier_code" label="档位" width="100" />
            <el-table-column label="上月销售额区间" min-width="220">
              <template #default="{ row }">{{ tierRange(row.min_amount, row.max_amount) }}</template>
            </el-table-column>
            <el-table-column label="本月提成" width="120">
              <template #default="{ row }">{{ formatRate(row.commission_rate) }}</template>
            </el-table-column>
            <el-table-column prop="sort_order" label="排序" width="80" />
            <el-table-column label="操作" width="90" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openTier(row)">编辑</el-button>
              </template>
            </el-table-column>
            <template #empty>
              <el-empty description="还没有阶梯配置" />
            </template>
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="reviewVisible" title="红娘入驻审核" width="640px" :close-on-click-modal="false">
      <div v-if="current" class="stack">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="姓名">{{ current.real_name }}</el-descriptions-item>
          <el-descriptions-item label="城市">{{ current.city || '—' }}</el-descriptions-item>
          <el-descriptions-item label="微信号">{{ current.wechat_id || '—' }}</el-descriptions-item>
          <el-descriptions-item label="邀请码">{{ current.invite_code }}</el-descriptions-item>
          <el-descriptions-item label="用户 ID">{{ current.user_id }}</el-descriptions-item>
          <el-descriptions-item label="上级红娘">{{ current.parent_matchmaker_id ?? '—' }}</el-descriptions-item>
          <el-descriptions-item label="简介" :span="2">{{ current.intro || '—' }}</el-descriptions-item>
          <el-descriptions-item label="历史备注" :span="2">{{ current.audit_remark || '—' }}</el-descriptions-item>
        </el-descriptions>
        <el-radio-group v-model="action">
          <el-radio value="approved">通过</el-radio>
          <el-radio value="rejected">驳回</el-radio>
        </el-radio-group>
        <template v-if="action === 'approved'">
          <div class="filters">
            <span>等级</span>
            <el-select v-model="level" style="width: 220px">
              <el-option :value="1" label="L1 热心红娘" />
              <el-option :value="2" label="L2 线上红娘合伙人" />
              <el-option :value="3" label="L3 实体店红娘" />
            </el-select>
          </div>
          <div class="filters">
            <span>提成比例</span>
            <el-input-number v-model="percent" :min="10" :max="30" :step="1" :precision="2" />
            <span class="muted">%，对应接口 0.10–0.30</span>
          </div>
        </template>
        <el-input v-model="remark" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="审核备注" />
      </div>
      <template #footer>
        <el-button @click="reviewVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitReview">提交审核</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="recalcVisible" title="方案 B 月度业绩重算" width="720px" :close-on-click-modal="false">
      <div class="stack">
        <el-alert
          type="info"
          :closable="false"
          show-icon
          title="统计所选月份内未撤销的订单实付，写回月度快照，并更新已入驻红娘的当前提成比例。"
        />
        <div class="filters">
          <span>核算月份</span>
          <el-date-picker v-model="yearMonth" type="month" value-format="YYYY-MM" placeholder="选择月份" />
          <el-button type="primary" :loading="saving" @click="submitRecalc">开始重算</el-button>
        </div>
        <template v-if="recalcResult">
          <el-alert
            type="success"
            :closable="false"
            :title="`已重算 ${recalcResult.year_month}，更新 ${recalcResult.updated_count} 位已入驻红娘`"
          />
          <el-table :data="recalcResult.items" size="small">
            <el-table-column prop="matchmaker_id" label="红娘 ID" width="100" />
            <el-table-column prop="tier_code" label="档位" width="90" />
            <el-table-column label="有效销售额">
              <template #default="{ row }">{{ formatMoney(row.valid_sales_amount) }}</template>
            </el-table-column>
            <el-table-column label="提成比例">
              <template #default="{ row }">{{ formatRate(row.achieved_rate) }}</template>
            </el-table-column>
            <template #empty>
              <el-empty description="该月没有已通过审核的红娘" />
            </template>
          </el-table>
        </template>
      </div>
    </el-dialog>

    <el-dialog v-model="tierVisible" title="编辑阶梯比例" width="520px" :close-on-click-modal="false">
      <div v-if="editingTier" class="stack">
        <p class="lead">档位 {{ editingTier.tier_code }}，排序 {{ editingTier.sort_order }}</p>
        <div class="filters">
          <span>销售额下限</span>
          <el-input-number v-model="tierMin" :min="0" :precision="2" :step="100" />
        </div>
        <el-checkbox v-model="tierUnlimited">无上限</el-checkbox>
        <div v-if="!tierUnlimited" class="filters">
          <span>销售额上限</span>
          <el-input-number v-model="tierMax" :min="0" :precision="2" :step="100" />
        </div>
        <div class="filters">
          <span>提成比例</span>
          <el-input-number v-model="tierPercent" :min="0" :max="100" :precision="2" :step="1" />
          <span class="muted">%</span>
        </div>
      </div>
      <template #footer>
        <el-button @click="tierVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitTier">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>
