<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import StatusTag from '@/components/StatusTag.vue'
import { deleteRealnameImage, fetchRealnameImage, listRealnameAudits, reviewRealname } from '@/api/admin'
import { notifyError } from '@/api/http'
import type { RealnameItem } from '@/api/types'
import { refreshBadges } from '@/stores/badges'
import { formatDateTime, providerLabel } from '@/utils/format'

const status = ref('pending')
const loading = ref(false)
const saving = ref(false)
const items = ref<RealnameItem[]>([])
const visible = ref(false)
const current = ref<RealnameItem | null>(null)
const remark = ref('')
const imageUrl = ref('')
const imageLoading = ref(false)
const imageError = ref('')

let objectUrl = ''

function revokeImage() {
  if (objectUrl) URL.revokeObjectURL(objectUrl)
  objectUrl = ''
  imageUrl.value = ''
}

async function load() {
  loading.value = true
  try {
    items.value = await listRealnameAudits(status.value)
  } catch (error) {
    notifyError(error, '实名审核列表加载失败')
  } finally {
    loading.value = false
  }
}

async function loadPrivateImage(record: RealnameItem) {
  revokeImage()
  imageError.value = ''
  if (!record.has_image) {
    imageError.value = '这条记录没有证件原图'
    return
  }
  imageLoading.value = true
  try {
    const blob = await fetchRealnameImage(record.id)
    if (blob.type.includes('json') || blob.type.includes('text')) {
      imageError.value = '证件照加载失败'
      return
    }
    objectUrl = URL.createObjectURL(blob)
    imageUrl.value = objectUrl
  } catch {
    imageError.value = '证件照不存在或当前账号无权查看'
  } finally {
    imageLoading.value = false
  }
}

function openAudit(row: RealnameItem) {
  current.value = row
  remark.value = row.remark || ''
  visible.value = true
  void loadPrivateImage(row)
}

async function decide(action: 'approved' | 'rejected') {
  if (!current.value || saving.value) return
  const text = remark.value.trim()
  if (action === 'rejected' && !text) {
    ElMessage.warning('驳回时请填写原因')
    return
  }
  try {
    await ElMessageBox.confirm(
      action === 'approved' ? '通过后，该用户会获得已实名标识。' : '驳回后，用户需要重新提交实名资料。',
      action === 'approved' ? '确认通过实名？' : '确认驳回实名？',
      { type: action === 'approved' ? 'success' : 'warning' },
    )
  } catch {
    return
  }
  saving.value = true
  try {
    await reviewRealname(current.value.id, { action, remark: text })
    ElMessage.success(action === 'approved' ? '实名已通过' : '实名已驳回')
    visible.value = false
    await load()
    void refreshBadges().catch(() => undefined)
  } catch (error) {
    notifyError(error, '实名审核提交失败')
  } finally {
    saving.value = false
  }
}

async function cleanupImage() {
  if (!current.value?.has_image || saving.value) return
  try {
    await ElMessageBox.confirm('将从私有目录删除证件原图，且不可恢复。建议在审核完成后再清理。', '审后清理证件原图', {
      type: 'warning',
      confirmButtonText: '确认清理',
    })
  } catch {
    return
  }
  saving.value = true
  try {
    await deleteRealnameImage(current.value.id)
    current.value.has_image = false
    current.value.private_image_path = ''
    const target = items.value.find((item) => item.id === current.value?.id)
    if (target) {
      target.has_image = false
      target.private_image_path = ''
    }
    revokeImage()
    imageError.value = '原图已清理'
    ElMessage.success('证件原图已清理')
  } catch (error) {
    notifyError(error, '清理证件原图失败')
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

onBeforeUnmount(() => {
  revokeImage()
})
</script>

<template>
  <div class="page">
    <p class="lead">证件号只展示掩码。预览原图时会带管理员 Token 拉取私有文件，关闭窗口后释放本地预览地址。</p>
    <div class="panel" v-loading="loading">
      <div class="toolbar">
        <el-radio-group v-model="status">
          <el-radio-button value="pending">待审核</el-radio-button>
          <el-radio-button value="approved">已通过</el-radio-button>
          <el-radio-button value="rejected">已驳回</el-radio-button>
          <el-radio-button value="all">全部</el-radio-button>
        </el-radio-group>
      </div>
      <p class="panel-note">接口最多返回最近 100 条。身份证号不会明文返回。</p>
      <el-table :data="items" stripe>
        <el-table-column prop="id" label="记录 ID" width="90" />
        <el-table-column prop="user_id" label="用户 ID" width="90" />
        <el-table-column prop="real_name" label="姓名" width="120" />
        <el-table-column label="证件号" min-width="180">
          <template #default="{ row }"><span class="mono">{{ row.id_card_masked }}</span></template>
        </el-table-column>
        <el-table-column label="渠道" width="90">
          <template #default="{ row }">{{ providerLabel(row.provider) }}</template>
        </el-table-column>
        <el-table-column label="原图" width="80">
          <template #default="{ row }">{{ row.has_image ? '有' : '无' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }"><StatusTag :status="row.status" /></template>
        </el-table-column>
        <el-table-column label="提交时间" min-width="160">
          <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openAudit(row)">查看并审核</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="当前筛选下没有实名记录" />
        </template>
      </el-table>
    </div>

    <el-dialog v-model="visible" title="实名认证审核" width="760px" :close-on-click-modal="false" @closed="revokeImage">
      <div v-if="current" class="dialog-body stack">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="记录 ID">{{ current.id }}</el-descriptions-item>
          <el-descriptions-item label="用户 ID">{{ current.user_id }}</el-descriptions-item>
          <el-descriptions-item label="姓名">{{ current.real_name }}</el-descriptions-item>
          <el-descriptions-item label="证件号"><span class="mono">{{ current.id_card_masked }}</span></el-descriptions-item>
          <el-descriptions-item label="状态"><StatusTag :status="current.status" /></el-descriptions-item>
          <el-descriptions-item label="提交时间">{{ formatDateTime(current.created_at) }}</el-descriptions-item>
        </el-descriptions>
        <div v-loading="imageLoading" class="id-preview">
          <el-image v-if="imageUrl" :src="imageUrl" :preview-src-list="[imageUrl]" fit="contain" preview-teleported class="id-image" />
          <span v-else class="muted">{{ imageError || '正在读取私有证件照' }}</span>
        </div>
        <p class="panel-note">图片只在本次会话内存中展示，不会写成可公开访问的地址。</p>
        <el-input v-model="remark" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="审核备注" />
      </div>
      <template #footer>
        <el-button type="danger" plain :disabled="!current?.has_image" :loading="saving" @click="cleanupImage">审后清理证件原图</el-button>
        <el-button @click="visible = false">关闭</el-button>
        <el-button type="danger" plain :loading="saving" @click="decide('rejected')">驳回</el-button>
        <el-button type="primary" :loading="saving" @click="decide('approved')">通过</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.id-preview {
  min-height: 220px;
  border-radius: 12px;
  background: #fff1f2;
  display: grid;
  place-items: center;
  overflow: hidden;
}
.id-image {
  width: 100%;
  max-height: 360px;
}
</style>
