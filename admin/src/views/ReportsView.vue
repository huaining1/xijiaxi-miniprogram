<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import MediaThumb from '@/components/MediaThumb.vue'
import StatusTag from '@/components/StatusTag.vue'
import { handleReport, listReports } from '@/api/admin'
import { notifyError } from '@/api/http'
import type { ReportItem } from '@/api/types'
import { refreshBadges } from '@/stores/badges'
import { formatDateTime } from '@/utils/format'

const status = ref('pending')
const loading = ref(false)
const saving = ref(false)
const items = ref<ReportItem[]>([])
const visible = ref(false)
const current = ref<ReportItem | null>(null)
const action = ref<'resolved' | 'dismissed'>('resolved')
const banTarget = ref(false)
const remark = ref('')

async function load() {
  loading.value = true
  try {
    items.value = await listReports(status.value)
  } catch (error) {
    notifyError(error, '举报列表加载失败')
  } finally {
    loading.value = false
  }
}

function openHandle(row: ReportItem) {
  current.value = row
  action.value = row.status === 'dismissed' ? 'dismissed' : 'resolved'
  banTarget.value = false
  remark.value = ''
  visible.value = true
}

watch(action, (value) => {
  if (value !== 'resolved') banTarget.value = false
})

async function submit() {
  if (!current.value || saving.value) return
  const text = remark.value.trim()
  if (!text) {
    ElMessage.warning('请填写处置备注')
    return
  }
  const pieces = [action.value === 'resolved' ? '将按违规处置这条举报。' : '将驳回这条举报。']
  if (banTarget.value) pieces.push('同时把被举报用户设为封禁；管理员账号不会被封禁。')
  try {
    await ElMessageBox.confirm(pieces.join(''), '确认提交处置？', {
      type: banTarget.value ? 'warning' : 'info',
    })
  } catch {
    return
  }
  saving.value = true
  try {
    const result = await handleReport(current.value.id, {
      action: action.value,
      ban_target_user: banTarget.value,
      remark: text,
    })
    ElMessage.success(result.banned ? '已处置，并封禁被举报用户' : '举报已处理')
    visible.value = false
    await load()
    void refreshBadges().catch(() => undefined)
  } catch (error) {
    notifyError(error, '举报处置失败')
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
    <p class="lead">处理用户举报。选择处置时可以同时封禁被举报账号，驳回时不会封禁。</p>
    <div class="panel" v-loading="loading">
      <el-radio-group v-model="status">
        <el-radio-button value="pending">待处理</el-radio-button>
        <el-radio-button value="resolved">已处置</el-radio-button>
        <el-radio-button value="dismissed">已驳回</el-radio-button>
        <el-radio-button value="all">全部</el-radio-button>
      </el-radio-group>
      <p class="panel-note">接口最多返回最近 100 条。</p>
      <el-table :data="items" stripe>
        <el-table-column prop="id" label="举报 ID" width="90" />
        <el-table-column prop="reporter_id" label="举报人" width="100" />
        <el-table-column prop="target_user_id" label="被举报人" width="110" />
        <el-table-column prop="reason" label="原因" min-width="140" show-overflow-tooltip />
        <el-table-column prop="detail" label="补充说明" min-width="180" show-overflow-tooltip />
        <el-table-column label="证据" width="80">
          <template #default="{ row }">{{ row.evidence_urls.length }} 份</template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }"><StatusTag :status="row.status" domain="report" /></template>
        </el-table-column>
        <el-table-column label="时间" min-width="150">
          <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openHandle(row)">{{ row.status === 'pending' ? '处理' : '查看' }}</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="当前筛选下没有举报" />
        </template>
      </el-table>
    </div>

    <el-dialog v-model="visible" title="举报处置" width="680px" :close-on-click-modal="false">
      <div v-if="current" class="stack">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="举报 ID">{{ current.id }}</el-descriptions-item>
          <el-descriptions-item label="状态"><StatusTag :status="current.status" domain="report" /></el-descriptions-item>
          <el-descriptions-item label="举报人">#{{ current.reporter_id }}</el-descriptions-item>
          <el-descriptions-item label="被举报人">#{{ current.target_user_id }}</el-descriptions-item>
          <el-descriptions-item label="原因" :span="2">{{ current.reason }}</el-descriptions-item>
          <el-descriptions-item label="说明" :span="2">{{ current.detail || '—' }}</el-descriptions-item>
          <el-descriptions-item label="历史备注" :span="2">{{ current.handle_remark || '—' }}</el-descriptions-item>
        </el-descriptions>
        <div v-if="current.evidence_urls.length" class="evidence">
          <MediaThumb v-for="url in current.evidence_urls" :key="url" :url="url" />
        </div>
        <p v-else class="muted">没有上传证据</p>
        <el-radio-group v-model="action">
          <el-radio value="resolved">按违规处置</el-radio>
          <el-radio value="dismissed">驳回举报</el-radio>
        </el-radio-group>
        <el-checkbox v-model="banTarget" :disabled="action !== 'resolved'">同时封禁被举报用户</el-checkbox>
        <el-input v-model="remark" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="处置备注，会通知举报人" />
      </div>
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">提交处置</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.evidence {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
