<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { fetchSystemConfigs, updateSystemConfigs } from '@/api/admin'
import { notifyError } from '@/api/http'
import type { SystemConfigItem } from '@/api/types'
import { formatDateTime } from '@/utils/format'

const KNOWN_KEYS = [
  'audit_mode',
  'commission_freeze_days',
  'min_withdrawal_amount',
  'invite_protect_days',
  'user_service_agreement',
  'privacy_policy',
] as const

const loading = ref(false)
const saving = ref(false)
const loaded = ref(false)
const items = ref<SystemConfigItem[]>([])
const form = reactive({
  audit_mode: false,
  commission_freeze_days: 7,
  min_withdrawal_amount: '50.00',
  invite_protect_days: 90,
  user_service_agreement: '',
  privacy_policy: '',
})

const updatedAt = computed(() => {
  const map: Record<string, string> = {}
  for (const item of items.value) map[item.key] = formatDateTime(item.updated_at)
  return map
})

const extraItems = computed(() => items.value.filter((item) => !KNOWN_KEYS.includes(item.key as (typeof KNOWN_KEYS)[number])))

function isTruthy(value: string | undefined) {
  return ['1', 'true', 'yes', 'on'].includes((value || '').trim().toLowerCase())
}

function apply(configs: Record<string, string>) {
  form.audit_mode = isTruthy(configs.audit_mode)
  form.commission_freeze_days = Number(configs.commission_freeze_days || 7)
  form.min_withdrawal_amount = configs.min_withdrawal_amount || '50.00'
  form.invite_protect_days = Number(configs.invite_protect_days || 90)
  form.user_service_agreement = configs.user_service_agreement || ''
  form.privacy_policy = configs.privacy_policy || ''
}

async function load() {
  loading.value = true
  try {
    const data = await fetchSystemConfigs()
    items.value = data.items
    apply(data.configs)
    loaded.value = true
  } catch (error) {
    notifyError(error, '系统配置加载失败')
  } finally {
    loading.value = false
  }
}

function buildPayload(): Record<string, string> | null {
  if (!Number.isInteger(form.commission_freeze_days) || form.commission_freeze_days < 0 || form.commission_freeze_days > 365) {
    ElMessage.warning('冻结天数需为 0 到 365 的整数')
    return null
  }
  if (!Number.isInteger(form.invite_protect_days) || form.invite_protect_days < 1 || form.invite_protect_days > 3650) {
    ElMessage.warning('锁粉保护期需为 1 到 3650 的整数')
    return null
  }
  const amount = Number(form.min_withdrawal_amount)
  if (!Number.isFinite(amount) || amount < 0) {
    ElMessage.warning('最低提现金额需为不小于 0 的数字')
    return null
  }
  return {
    audit_mode: form.audit_mode ? 'true' : 'false',
    commission_freeze_days: String(form.commission_freeze_days),
    min_withdrawal_amount: amount.toFixed(2),
    invite_protect_days: String(form.invite_protect_days),
    user_service_agreement: form.user_service_agreement,
    privacy_policy: form.privacy_policy,
  }
}

async function save() {
  if (!loaded.value || saving.value) return
  const payload = buildPayload()
  if (!payload) return
  if (!payload.user_service_agreement.trim() || !payload.privacy_policy.trim()) {
    try {
      await ElMessageBox.confirm('有协议正文是空的，用户端将看不到对应内容。仍要保存吗？', '确认保存', { type: 'warning' })
    } catch {
      return
    }
  }
  saving.value = true
  try {
    await updateSystemConfigs(payload)
    ElMessage.success('系统配置已保存')
  } catch (error) {
    notifyError(error, '系统配置保存失败')
    saving.value = false
    return
  }
  saving.value = false
  await load()
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page" v-loading="loading">
    <div class="page-head">
      <p class="lead">这些值会写回 system_configs，客户端通过公开配置接口读取。审核模式会直接影响小程序是否展示红娘入口。</p>
      <div class="filters">
        <el-button @click="load">重新加载</el-button>
        <el-button type="primary" :loading="saving" :disabled="!loaded" @click="save">保存配置</el-button>
      </div>
    </div>

    <section class="panel stack audit-panel">
      <div class="audit-head">
        <div>
          <h2>微信提审审核模式</h2>
          <p class="lead">配置键 <span class="mono">audit_mode</span>。开启后客户端应按提审要求隐藏红娘招募和分佣入口。</p>
        </div>
        <el-switch v-model="form.audit_mode" active-text="开启" inactive-text="关闭" />
      </div>
      <el-alert
        v-if="form.audit_mode"
        type="warning"
        :closable="false"
        show-icon
        title="当前处于审核模式。保存后，小程序应隐藏红娘 Tab 等敏感能力。"
      />
      <el-alert v-else type="success" :closable="false" show-icon title="当前为正常运营模式。" />
      <p class="panel-note">最近更新：{{ updatedAt.audit_mode || '—' }}</p>
    </section>

    <section class="panel">
      <el-form label-width="140px">
        <el-form-item label="佣金冻结天数">
          <el-input-number v-model="form.commission_freeze_days" :min="0" :max="365" :step="1" />
          <span class="field-note">commission_freeze_days · {{ updatedAt.commission_freeze_days || '—' }}</span>
        </el-form-item>
        <el-form-item label="最低提现金额">
          <el-input v-model="form.min_withdrawal_amount" style="width: 180px" placeholder="50.00" />
          <span class="field-note">min_withdrawal_amount，单位元 · {{ updatedAt.min_withdrawal_amount || '—' }}</span>
        </el-form-item>
        <el-form-item label="锁粉保护期">
          <el-input-number v-model="form.invite_protect_days" :min="1" :max="3650" :step="1" />
          <span class="field-note">invite_protect_days，单位天 · {{ updatedAt.invite_protect_days || '—' }}</span>
        </el-form-item>
        <el-form-item label="用户服务协议">
          <el-input v-model="form.user_service_agreement" type="textarea" :rows="6" />
          <span class="field-note">user_service_agreement · {{ updatedAt.user_service_agreement || '—' }}</span>
        </el-form-item>
        <el-form-item label="隐私政策">
          <el-input v-model="form.privacy_policy" type="textarea" :rows="6" />
          <span class="field-note">privacy_policy · {{ updatedAt.privacy_policy || '—' }}</span>
        </el-form-item>
      </el-form>
    </section>

    <section v-if="extraItems.length" class="panel">
      <h2 class="section-title">其他配置</h2>
      <p class="panel-note">以下键不在本页表单中，保存上面的配置不会删除它们。</p>
      <el-table :data="extraItems" size="small">
        <el-table-column prop="key" label="键" width="220" />
        <el-table-column prop="value" label="值" show-overflow-tooltip />
        <el-table-column label="更新时间" width="170">
          <template #default="{ row }">{{ formatDateTime(row.updated_at) }}</template>
        </el-table-column>
      </el-table>
    </section>
  </div>
</template>

<style scoped>
.audit-panel {
  padding-bottom: 16px;
}
.audit-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
}
.audit-head h2,
.section-title {
  margin: 0 0 6px;
  font-size: 16px;
}
.field-note {
  margin-left: 12px;
  color: var(--xjx-muted);
  font-size: 12px;
}
</style>
