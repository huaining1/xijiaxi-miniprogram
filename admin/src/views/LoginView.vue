<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { loginByPassword } from '@/api/admin'
import { notifyError, saveSession } from '@/api/http'
import { fetchPublicConfig } from '@/api/public'
import { safeInternalPath } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const formRef = ref<FormInstance>()
const submitting = ref(false)
const form = reactive({
  phone: '13800000000',
  password: 'Admin@123456',
  agreed: true,
})

const rules: FormRules = {
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { min: 11, max: 20, message: '手机号长度需为 11 到 20 位', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 64, message: '密码长度需为 6 到 64 位', trigger: 'blur' },
  ],
}

const agreementVisible = ref(false)
const agreementTitle = ref('')
const agreementBody = ref('')
const agreementLoading = ref(false)

function fillDemo() {
  form.phone = '13800000000'
  form.password = 'Admin@123456'
  form.agreed = true
}

async function openAgreement(kind: 'user_service_agreement' | 'privacy_policy') {
  agreementTitle.value = kind === 'user_service_agreement' ? '用户服务协议' : '隐私政策'
  agreementBody.value = ''
  agreementVisible.value = true
  agreementLoading.value = true
  try {
    const config = await fetchPublicConfig()
    agreementBody.value = config[kind]?.trim() || '后台尚未配置协议正文'
  } catch (error) {
    notifyError(error, '协议加载失败')
  } finally {
    agreementLoading.value = false
  }
}

async function submit() {
  if (submitting.value) return
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  if (!form.agreed) {
    ElMessage.warning('请先阅读并同意《用户服务协议》和《隐私政策》')
    return
  }
  submitting.value = true
  try {
    const data = await loginByPassword(form.phone.trim(), form.password)
    if (data.role !== 'admin') {
      ElMessage.error('该账号不是运营管理员，无法进入后台')
      return
    }
    saveSession({ token: data.access_token, userId: data.user_id, role: data.role })
    ElMessage.success('登录成功')
    await router.replace(safeInternalPath(route.query.redirect))
  } catch (error) {
    notifyError(error, '登录失败')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <section class="intro">
      <div class="brand-row">
        <span class="mark">喜</span>
        <div>
          <strong>喜+喜</strong>
          <small>同城严肃婚恋 · 运营管理后台</small>
        </div>
      </div>
      <h1>把审核、商品、红娘和打款放在同一张工作台。</h1>
      <ul>
        <li>资料修改走待审快照，驳回后继续展示上一版已过审资料。</li>
        <li>身份证原图只通过管理员 Token 预览，审核后可清理。</li>
        <li>人工退款会回退权益，并撤销对应红娘佣金。</li>
        <li>提成按上月业绩决定本月比例，打款由财务手工确认。</li>
      </ul>
    </section>
    <section class="card">
      <h2>管理员登录</h2>
      <p class="lead">登录接口会校验角色，只有 role 为 admin 的账号可以进入。</p>
      <div class="demo">
        <strong>本地测试管理员</strong>
        <p>手机号 <code>13800000000</code></p>
        <p>密码 <code>Admin@123456</code></p>
        <el-button link type="primary" native-type="button" @click="fillDemo">填入测试账号</el-button>
      </div>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="submit">
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="form.phone" maxlength="20" autocomplete="username" placeholder="请输入管理员手机号" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            maxlength="64"
            show-password
            autocomplete="current-password"
            placeholder="请输入密码"
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="form.agreed">
            已阅读并同意
            <el-button link type="primary" native-type="button" @click="openAgreement('user_service_agreement')">《用户服务协议》</el-button>
            与
            <el-button link type="primary" native-type="button" @click="openAgreement('privacy_policy')">《隐私政策》</el-button>
          </el-checkbox>
        </el-form-item>
        <el-button class="submit" type="primary" native-type="submit" :loading="submitting">进入后台</el-button>
      </el-form>
    </section>

    <el-dialog v-model="agreementVisible" :title="agreementTitle" width="640px">
      <div v-loading="agreementLoading" class="agreement">{{ agreementBody || '正在读取协议正文' }}</div>
    </el-dialog>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(280px, 1.1fr) minmax(320px, 460px);
  background:
    radial-gradient(circle at 12% 18%, rgba(225, 29, 72, 0.16), transparent 28%),
    linear-gradient(160deg, #fff7f6 0%, #fde8ec 48%, #fff 100%);
}
.intro {
  padding: 72px 64px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.brand-row {
  display: flex;
  gap: 12px;
  align-items: center;
}
.mark {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  background: #e11d48;
  color: #fff;
  display: grid;
  place-items: center;
  font-size: 24px;
  font-weight: 700;
}
.brand-row strong {
  display: block;
  font-size: 20px;
}
.brand-row small,
.intro li {
  color: var(--xjx-muted);
}
.intro h1 {
  margin: 28px 0 18px;
  font-size: 36px;
  line-height: 1.35;
  max-width: 560px;
}
.intro ul {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-width: 520px;
}
.card {
  margin: auto 48px auto 0;
  background: #fff;
  border-radius: 24px;
  padding: 32px 28px;
  border: 1px solid var(--xjx-line);
  box-shadow: 0 24px 60px rgba(120, 24, 46, 0.08);
}
.card h2 {
  margin: 0 0 6px;
}
.demo {
  margin: 16px 0;
  padding: 12px 14px;
  border-radius: 14px;
  background: #fff1f2;
}
.demo p {
  margin: 6px 0 0;
}
.demo code {
  font-family: ui-monospace, Consolas, monospace;
}
.submit {
  width: 100%;
  height: 42px;
}
.agreement {
  min-height: 120px;
  white-space: pre-wrap;
  line-height: 1.7;
}
@media (max-width: 900px) {
  .login-page {
    grid-template-columns: 1fr;
  }
  .intro {
    padding: 32px 20px 0;
  }
  .intro h1 {
    font-size: 28px;
  }
  .card {
    margin: 20px;
  }
}
</style>
