<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import ProfileValue from '@/components/ProfileValue.vue'
import StatusTag from '@/components/StatusTag.vue'
import { listProfileAudits, reviewProfile } from '@/api/admin'
import { notifyError } from '@/api/http'
import type { ProfileItem } from '@/api/types'
import { refreshBadges } from '@/stores/badges'
import { genderLabel, phoneText } from '@/utils/format'

const PROFILE_FIELDS = [
  { key: 'nickname', label: '昵称' },
  { key: 'gender', label: '性别' },
  { key: 'birth_year', label: '出生年份' },
  { key: 'height_cm', label: '身高' },
  { key: 'city', label: '城市' },
  { key: 'district', label: '区县' },
  { key: 'education', label: '学历' },
  { key: 'income_range', label: '年薪范围' },
  { key: 'occupation', label: '职业' },
  { key: 'marital_status', label: '婚姻状况' },
  { key: 'housing_status', label: '购房' },
  { key: 'car_status', label: '购车' },
  { key: 'bio', label: '自我介绍' },
  { key: 'avatar_url', label: '头像' },
  { key: 'photos', label: '生活照' },
  { key: 'pref_age_min', label: '期望年龄下限' },
  { key: 'pref_age_max', label: '期望年龄上限' },
  { key: 'pref_height_min', label: '期望身高下限' },
  { key: 'pref_city', label: '期望城市' },
  { key: 'pref_education', label: '期望学历' },
  { key: 'pref_desc', label: '择偶说明' },
] as const

interface CompareRow {
  key: string
  label: string
  official: unknown
  next: unknown
  has: boolean
  changed: boolean
}

const status = ref('pending')
const keyword = ref('')
const loading = ref(false)
const saving = ref(false)
const items = ref<ProfileItem[]>([])
const visible = ref(false)
const current = ref<ProfileItem | null>(null)
const remark = ref('')

const filtered = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  if (!query) return items.value
  return items.value.filter((row) =>
    [row.user_id, row.nickname, row.phone, row.city, row.education].join(' ').toLowerCase().includes(query),
  )
})

const compareRows = computed<CompareRow[]>(() => {
  const row = current.value
  if (!row) return []
  const pending = row.pending_profile || {}
  const known = new Set<string>(PROFILE_FIELDS.map((field) => field.key))
  const fields = [
    ...PROFILE_FIELDS.map((field) => ({ key: field.key, label: field.label })),
    ...Object.keys(pending)
      .filter((key) => !known.has(key))
      .map((key) => ({ key, label: key })),
  ]
  return fields.map((field) => {
    const official = (row as unknown as Record<string, unknown>)[field.key]
    const has = Object.prototype.hasOwnProperty.call(pending, field.key)
    const next = has ? pending[field.key] : undefined
    return {
      key: field.key,
      label: field.label,
      official,
      next,
      has,
      changed: has && JSON.stringify(official ?? null) !== JSON.stringify(next ?? null),
    }
  })
})

const dialogTitle = computed(() => {
  if (!current.value) return '资料审核'
  return current.value.has_pending_edit ? `修改快照 · ${current.value.nickname}` : `首次审核 · ${current.value.nickname}`
})

function queueLabel(row: ProfileItem) {
  if (row.has_pending_edit) return '修改待审快照'
  if (row.profile_audit_status === 'pending') return '首次审核'
  return ''
}

function rowClass({ row }: { row: CompareRow }) {
  return row.changed ? 'row-changed' : ''
}

async function load() {
  loading.value = true
  try {
    items.value = await listProfileAudits(status.value)
  } catch (error) {
    notifyError(error, '资料审核列表加载失败')
  } finally {
    loading.value = false
  }
}

function openAudit(row: ProfileItem) {
  current.value = row
  remark.value = ''
  visible.value = true
}

async function decide(action: 'approved' | 'rejected') {
  if (!current.value || saving.value) return
  const text = remark.value.trim()
  if (action === 'rejected' && !text) {
    ElMessage.warning('驳回时请填写原因，用户会在通知里看到')
    return
  }
  const editing = current.value.has_pending_edit
  const message =
    action === 'approved'
      ? editing
        ? '通过后，待审快照会覆盖当前正式资料。'
        : '通过后，该用户资料会进入推荐与筛选池。'
      : editing
        ? '驳回后将丢弃本次快照，继续展示上一版已过审资料。'
        : '驳回后，用户需要调整资料并重新提交。'
  try {
    await ElMessageBox.confirm(message, action === 'approved' ? '确认通过资料？' : '确认驳回资料？', {
      type: action === 'approved' ? 'success' : 'warning',
      confirmButtonText: action === 'approved' ? '通过' : '驳回',
    })
  } catch {
    return
  }
  saving.value = true
  try {
    await reviewProfile(current.value.user_id, { action, remark: text })
    ElMessage.success(action === 'approved' ? '已通过' : '已驳回')
    visible.value = false
    await load()
    void refreshBadges().catch(() => undefined)
  } catch (error) {
    notifyError(error, '审核提交失败')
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
    <p class="lead">首次提交通过后才进入推荐池。已过审用户的修改保存在待审快照里，审核期间对外仍展示上一版。</p>
    <div class="panel" v-loading="loading">
      <div class="toolbar">
        <el-radio-group v-model="status">
          <el-radio-button value="pending">待审核</el-radio-button>
          <el-radio-button value="approved">已通过</el-radio-button>
          <el-radio-button value="rejected">已驳回</el-radio-button>
          <el-radio-button value="all">全部</el-radio-button>
        </el-radio-group>
        <el-input v-model="keyword" clearable placeholder="搜索昵称 / 手机号 / 城市 / 用户 ID" style="width: 280px" />
      </div>
      <p class="panel-note">接口最多返回最近 100 条。</p>
      <el-table :data="filtered" stripe>
        <el-table-column prop="user_id" label="用户 ID" width="90" />
        <el-table-column prop="nickname" label="昵称" min-width="120" />
        <el-table-column label="性别" width="70">
          <template #default="{ row }">{{ genderLabel(row.gender) }}</template>
        </el-table-column>
        <el-table-column label="年龄" width="70">
          <template #default="{ row }">{{ row.age ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="city" label="城市" width="100" />
        <el-table-column prop="education" label="学历" width="90" />
        <el-table-column label="队列" width="140">
          <template #default="{ row }">
            <el-tag v-if="queueLabel(row)" type="warning" effect="plain" round>{{ queueLabel(row) }}</el-tag>
            <StatusTag v-else :status="row.profile_audit_status" />
          </template>
        </el-table-column>
        <el-table-column label="实名" width="90">
          <template #default="{ row }">
            <el-tag :type="row.is_realname_verified ? 'success' : 'info'" effect="plain" round>
              {{ row.is_realname_verified ? '已实名' : '未实名' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="完整度" width="90">
          <template #default="{ row }">{{ row.completeness_score }}%</template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openAudit(row)">审核对比</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty :description="keyword ? '没有匹配的记录' : '当前筛选下没有资料'" />
        </template>
      </el-table>
    </div>

    <el-dialog v-model="visible" :title="dialogTitle" :width="current?.has_pending_edit ? '980px' : '760px'" :close-on-click-modal="false">
      <div v-if="current" class="dialog-body stack">
        <el-alert
          v-if="current.has_pending_edit"
          type="warning"
          :closable="false"
          show-icon
          title="这是已过审用户的修改快照。通过后覆盖正式资料；驳回后继续展示上一版。"
        />
        <el-alert
          v-else-if="current.profile_audit_status === 'pending'"
          type="info"
          :closable="false"
          show-icon
          title="这是首次提交。通过后才会进入推荐与筛选池。"
        />
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="用户 ID">{{ current.user_id }}</el-descriptions-item>
          <el-descriptions-item label="手机号">{{ phoneText(current.phone) }}</el-descriptions-item>
          <el-descriptions-item label="账号状态"><StatusTag :status="current.status" domain="account" /></el-descriptions-item>
          <el-descriptions-item label="资料状态"><StatusTag :status="current.profile_audit_status" /></el-descriptions-item>
          <el-descriptions-item label="VIP">{{ current.is_vip ? `等级 ${current.vip_level}` : '否' }}</el-descriptions-item>
          <el-descriptions-item label="赠送牵线">{{ current.bonus_match_quota }} 次</el-descriptions-item>
          <el-descriptions-item label="上次审核备注" :span="2">{{ current.profile_audit_remark || '—' }}</el-descriptions-item>
        </el-descriptions>

        <el-table v-if="current.has_pending_edit" :data="compareRows" :row-class-name="rowClass" size="small">
          <el-table-column prop="label" label="字段" width="140" />
          <el-table-column label="正式资料">
            <template #default="{ row }">
              <ProfileValue :field-key="row.key" :value="row.official" :age="row.key === 'birth_year' ? current?.age : null" />
            </template>
          </el-table-column>
          <el-table-column label="待审快照">
            <template #default="{ row }">
              <span v-if="!row.has" class="muted">未修改</span>
              <ProfileValue v-else :field-key="row.key" :value="row.next" />
            </template>
          </el-table-column>
        </el-table>
        <el-descriptions v-else :column="1" border size="small">
          <el-descriptions-item v-for="field in compareRows" :key="field.key" :label="field.label">
            <ProfileValue :field-key="field.key" :value="field.official" :age="field.key === 'birth_year' ? current.age : null" />
          </el-descriptions-item>
        </el-descriptions>

        <el-input v-model="remark" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="审核备注，驳回时建议写明原因" />
      </div>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="danger" plain :loading="saving" @click="decide('rejected')">驳回</el-button>
        <el-button type="primary" :loading="saving" @click="decide('approved')">通过</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
:deep(.row-changed) {
  --el-table-tr-bg-color: #fff1f2;
}
</style>
