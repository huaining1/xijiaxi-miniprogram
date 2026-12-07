<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import StatusTag from '@/components/StatusTag.vue'
import { createPlan, listOrders, listPlans, refundOrder, updatePlan } from '@/api/admin'
import { notifyError } from '@/api/http'
import type { AdminOrder, ProductPlan } from '@/api/types'
import { channelLabel, formatDateTime, formatMoney, phoneText, planTypeLabel } from '@/utils/format'

const tab = ref('plans')
const planLoading = ref(false)
const orderLoading = ref(false)
const saving = ref(false)
const plans = ref<ProductPlan[]>([])
const orders = ref<AdminOrder[]>([])
const planType = ref('all')
const orderStatus = ref('all')
const orderKeyword = ref('')

const planVisible = ref(false)
const editingId = ref<number | null>(null)
const planForm = reactive({
  code: '',
  name: '',
  plan_type: 'vip' as 'vip' | 'match_pack',
  price: 68,
  original_price: 98,
  duration_days: 30,
  vip_level: 1,
  daily_match_limit: 25,
  pack_count: 0,
  benefitsText: '',
  is_active: true,
  sort_order: 1,
})

const refundVisible = ref(false)
const refundTarget = ref<AdminOrder | null>(null)
const refundRemark = ref('')

const shownPlans = computed(() => {
  if (planType.value === 'all') return plans.value
  return plans.value.filter((item) => item.plan_type === planType.value)
})

const shownOrders = computed(() => {
  const query = orderKeyword.value.trim().toLowerCase()
  return orders.value.filter((item) => {
    if (orderStatus.value !== 'all' && item.status !== orderStatus.value) return false
    if (!query) return true
    return [item.order_no, item.user_id, item.user_phone, item.plan_name, item.plan_code]
      .join(' ')
      .toLowerCase()
      .includes(query)
  })
})

function resetPlanForm() {
  planForm.code = ''
  planForm.name = ''
  planForm.plan_type = 'vip'
  planForm.price = 68
  planForm.original_price = 98
  planForm.duration_days = 30
  planForm.vip_level = 1
  planForm.daily_match_limit = 25
  planForm.pack_count = 0
  planForm.benefitsText = ''
  planForm.is_active = true
  planForm.sort_order = plans.value.length + 1
}

function openCreate() {
  editingId.value = null
  resetPlanForm()
  planVisible.value = true
}

function openEdit(row: ProductPlan) {
  editingId.value = row.id
  planForm.code = row.code
  planForm.name = row.name
  planForm.plan_type = row.plan_type === 'match_pack' ? 'match_pack' : 'vip'
  planForm.price = row.price
  planForm.original_price = row.original_price
  planForm.duration_days = row.duration_days
  planForm.vip_level = row.vip_level
  planForm.daily_match_limit = row.daily_match_limit
  planForm.pack_count = row.pack_count
  planForm.benefitsText = (row.benefits || []).join('\n')
  planForm.is_active = row.is_active
  planForm.sort_order = row.sort_order
  planVisible.value = true
}

function benefits(): string[] {
  return planForm.benefitsText
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function validatePlan(): boolean {
  if (!editingId.value && planForm.code.trim().length < 2) {
    ElMessage.warning('请填写至少 2 位的套餐编码')
    return false
  }
  if (!planForm.name.trim()) {
    ElMessage.warning('请填写套餐名称')
    return false
  }
  if (!(planForm.price > 0) || !(planForm.original_price > 0)) {
    ElMessage.warning('现价和划线价都要大于 0')
    return false
  }
  if (!planForm.duration_days || planForm.duration_days < 1) {
    ElMessage.warning('有效天数至少为 1')
    return false
  }
  return true
}

async function submitPlan() {
  if (!validatePlan() || saving.value) return
  const payload = {
    name: planForm.name.trim(),
    price: planForm.price,
    original_price: planForm.original_price,
    duration_days: planForm.duration_days,
    vip_level: planForm.vip_level,
    daily_match_limit: planForm.daily_match_limit,
    pack_count: planForm.pack_count,
    benefits: benefits(),
    is_active: planForm.is_active,
    sort_order: planForm.sort_order,
  }
  saving.value = true
  try {
    if (editingId.value) {
      await updatePlan(editingId.value, payload)
      ElMessage.success('套餐已更新')
    } else {
      await createPlan({
        ...payload,
        code: planForm.code.trim(),
        plan_type: planForm.plan_type,
      })
      ElMessage.success('套餐已创建')
    }
    planVisible.value = false
    await loadPlans()
  } catch (error) {
    notifyError(error, '套餐保存失败')
  } finally {
    saving.value = false
  }
}

async function toggleActive(row: ProductPlan, active: boolean) {
  try {
    await updatePlan(row.id, { is_active: active })
    row.is_active = active
    ElMessage.success(active ? `已上架 ${row.name}` : `已下架 ${row.name}`)
  } catch (error) {
    notifyError(error, '更新上下架失败')
  }
}

async function loadPlans() {
  planLoading.value = true
  try {
    plans.value = await listPlans()
  } catch (error) {
    notifyError(error, '套餐列表加载失败')
  } finally {
    planLoading.value = false
  }
}

async function loadOrders() {
  orderLoading.value = true
  try {
    orders.value = await listOrders()
  } catch (error) {
    notifyError(error, '订单列表加载失败')
  } finally {
    orderLoading.value = false
  }
}

function openRefund(row: AdminOrder) {
  refundTarget.value = row
  refundRemark.value = ''
  refundVisible.value = true
}

async function submitRefund() {
  if (!refundTarget.value || saving.value) return
  const text = refundRemark.value.trim()
  if (!text) {
    ElMessage.warning('请填写退款原因')
    return
  }
  try {
    await ElMessageBox.confirm(
      '订单会标记为已退款；VIP 扣回对应天数，次卡剩余次数清零；关联红娘佣金改为已撤销，并扣减当月有效销售额。',
      '确认人工标记退款？',
      { type: 'warning', confirmButtonText: '确认退款' },
    )
  } catch {
    return
  }
  saving.value = true
  try {
    const result = await refundOrder(refundTarget.value.order_no, text)
    ElMessage.success(`已退款，撤销佣金 ${formatMoney(result.commission_reversed_amount)}`)
    refundVisible.value = false
    await loadOrders()
  } catch (error) {
    notifyError(error, '退款失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  void loadPlans()
  void loadOrders()
})
</script>

<template>
  <div class="page">
    <p class="lead">VIP 时间卡和牵线次卡共用商品表。已支付订单可以人工退款，并联动回退权益与佣金。</p>
    <el-tabs v-model="tab">
      <el-tab-pane label="商品套餐" name="plans">
        <div class="panel" v-loading="planLoading">
          <div class="toolbar">
            <el-radio-group v-model="planType">
              <el-radio-button value="all">全部</el-radio-button>
              <el-radio-button value="vip">VIP 时间卡</el-radio-button>
              <el-radio-button value="match_pack">牵线次卡</el-radio-button>
            </el-radio-group>
            <el-button type="primary" @click="openCreate">新增套餐</el-button>
          </div>
          <el-table :data="shownPlans" stripe>
            <el-table-column prop="code" label="编码" width="140" />
            <el-table-column prop="name" label="名称" min-width="140" />
            <el-table-column label="类型" width="120">
              <template #default="{ row }">{{ planTypeLabel(row.plan_type) }}</template>
            </el-table-column>
            <el-table-column label="现价" width="110">
              <template #default="{ row }">{{ formatMoney(row.price) }}</template>
            </el-table-column>
            <el-table-column label="划线价" width="110">
              <template #default="{ row }"><span class="muted">{{ formatMoney(row.original_price) }}</span></template>
            </el-table-column>
            <el-table-column label="有效期" width="90">
              <template #default="{ row }">{{ row.duration_days }} 天</template>
            </el-table-column>
            <el-table-column label="每日牵线" width="100">
              <template #default="{ row }">{{ row.plan_type === 'vip' ? `${row.daily_match_limit} 次` : '—' }}</template>
            </el-table-column>
            <el-table-column label="次数" width="80">
              <template #default="{ row }">{{ row.plan_type === 'match_pack' ? row.pack_count : '—' }}</template>
            </el-table-column>
            <el-table-column label="权益" min-width="180">
              <template #default="{ row }">
                <div class="benefit-list">
                  <el-tag v-for="item in row.benefits.slice(0, 2)" :key="item" effect="plain">{{ item }}</el-tag>
                  <span v-if="row.benefits.length > 2" class="muted">+{{ row.benefits.length - 2 }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="上架" width="80">
              <template #default="{ row }">
                <el-switch :model-value="row.is_active" @change="(value: string | number | boolean) => toggleActive(row, Boolean(value))" />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="80" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
              </template>
            </el-table-column>
            <template #empty>
              <el-empty description="还没有套餐" />
            </template>
          </el-table>
        </div>
      </el-tab-pane>
      <el-tab-pane label="订单与退款" name="orders">
        <div class="panel" v-loading="orderLoading">
          <div class="toolbar">
            <el-radio-group v-model="orderStatus">
              <el-radio-button value="all">全部</el-radio-button>
              <el-radio-button value="pending">待支付</el-radio-button>
              <el-radio-button value="paid">已支付</el-radio-button>
              <el-radio-button value="refunded">已退款</el-radio-button>
            </el-radio-group>
            <el-input v-model="orderKeyword" clearable placeholder="搜索订单号 / 用户 / 套餐" style="width: 260px" />
          </div>
          <p class="panel-note">接口最多返回最近 100 笔。只有已支付订单可以标记退款。</p>
          <el-table :data="shownOrders" stripe>
            <el-table-column prop="order_no" label="订单号" min-width="180" />
            <el-table-column label="用户" min-width="140">
              <template #default="{ row }">#{{ row.user_id }} · {{ phoneText(row.user_phone) }}</template>
            </el-table-column>
            <el-table-column prop="plan_name" label="套餐" min-width="140" />
            <el-table-column label="类型" width="120">
              <template #default="{ row }">{{ planTypeLabel(row.order_type) }}</template>
            </el-table-column>
            <el-table-column label="金额" width="110">
              <template #default="{ row }">{{ formatMoney(row.amount) }}</template>
            </el-table-column>
            <el-table-column label="渠道" width="110">
              <template #default="{ row }">{{ channelLabel(row.pay_channel) }}</template>
            </el-table-column>
            <el-table-column label="状态" width="110">
              <template #default="{ row }"><StatusTag :status="row.status" domain="order" /></template>
            </el-table-column>
            <el-table-column label="支付时间" min-width="150">
              <template #default="{ row }">{{ formatDateTime(row.paid_at) }}</template>
            </el-table-column>
            <el-table-column prop="refund_remark" label="退款备注" min-width="140" show-overflow-tooltip />
            <el-table-column label="操作" width="120" fixed="right">
              <template #default="{ row }">
                <el-button v-if="row.status === 'paid'" link type="danger" @click="openRefund(row)">人工退款</el-button>
                <span v-else class="muted">—</span>
              </template>
            </el-table-column>
            <template #empty>
              <el-empty description="没有符合条件的订单" />
            </template>
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="planVisible" :title="editingId ? '编辑套餐' : '新增套餐'" width="640px" :close-on-click-modal="false">
      <el-form label-width="108px">
        <el-form-item label="编码">
          <el-input v-model="planForm.code" :disabled="Boolean(editingId)" maxlength="32" placeholder="如 VIP_MONTH / PACK_5" />
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="planForm.name" maxlength="64" />
        </el-form-item>
        <el-form-item label="类型">
          <el-radio-group v-model="planForm.plan_type" :disabled="Boolean(editingId)">
            <el-radio value="vip">VIP 时间卡</el-radio>
            <el-radio value="match_pack">牵线次卡</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="现价">
          <el-input-number v-model="planForm.price" :min="0.01" :precision="2" :step="1" />
        </el-form-item>
        <el-form-item label="划线价">
          <el-input-number v-model="planForm.original_price" :min="0.01" :precision="2" :step="1" />
        </el-form-item>
        <el-form-item label="有效天数">
          <el-input-number v-model="planForm.duration_days" :min="1" :max="3650" :step="1" />
        </el-form-item>
        <el-form-item label="VIP 等级">
          <el-select v-model="planForm.vip_level" style="width: 180px">
            <el-option :value="0" label="无" />
            <el-option :value="1" label="VIP" />
            <el-option :value="2" label="SVIP" />
            <el-option :value="3" label="预留等级 3" />
          </el-select>
        </el-form-item>
        <el-form-item label="每日牵线">
          <el-input-number v-model="planForm.daily_match_limit" :min="0" :max="999" />
        </el-form-item>
        <el-form-item label="次卡次数">
          <el-input-number v-model="planForm.pack_count" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="planForm.sort_order" :min="0" :step="1" />
        </el-form-item>
        <el-form-item label="上架">
          <el-switch v-model="planForm.is_active" />
        </el-form-item>
        <el-form-item label="权益">
          <el-input v-model="planForm.benefitsText" type="textarea" :rows="4" placeholder="一行一条权益" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="planVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitPlan">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="refundVisible" title="人工标记退款" width="560px" :close-on-click-modal="false">
      <div v-if="refundTarget" class="stack">
        <el-alert
          type="warning"
          :closable="false"
          show-icon
          title="退款会回退该单 VIP 天数或清零次卡剩余次数，并把红娘对应佣金标记为已撤销。"
        />
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="订单号">{{ refundTarget.order_no }}</el-descriptions-item>
          <el-descriptions-item label="套餐">{{ refundTarget.plan_name }}</el-descriptions-item>
          <el-descriptions-item label="金额">{{ formatMoney(refundTarget.amount) }}</el-descriptions-item>
        </el-descriptions>
        <el-input v-model="refundRemark" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="退款原因，将写入订单并记入审核日志" />
      </div>
      <template #footer>
        <el-button @click="refundVisible = false">取消</el-button>
        <el-button type="danger" :loading="saving" @click="submitRefund">确认退款</el-button>
      </template>
    </el-dialog>
  </div>
</template>
