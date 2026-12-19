<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api, isMock, backendOnline, API_BASE } from '../api'
import { TOKEN_KEY, USER_KEY } from '../api/client'
import { demoAccounts } from '../mock/data'

const router = useRouter()
const form = ref({ username: '', password: '' })
const loading = ref(false)

const accounts = demoAccounts

async function submit() {
  if (!form.value.username || !form.value.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    const res = await api.login(form.value.username, form.value.password)
    localStorage.setItem(TOKEN_KEY, res.token)
    localStorage.setItem(USER_KEY, JSON.stringify({
      user_id: res.user_id,
      username: res.username,
      role: res.role,
      role_name: res.role_name,
      real_name: res.real_name || res.username
    }))
    ElMessage.success(`欢迎回来，${res.real_name || res.username}（${res.role_name}）`)
    router.push('/dashboard')
  } catch {
    /* 错误已由拦截器提示 */
  } finally {
    loading.value = false
  }
}

function fill(a) {
  form.value.username = a.username
  form.value.password = a.password
}

onMounted(() => {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
})
</script>

<template>
  <div class="login-page">
    <div class="login-box">
      <div class="login-title">标准物质智能管理系统</div>
      <div class="login-sub">杭州市质量计量科学研究院</div>

      <el-form :model="form" @submit.prevent="submit">
        <el-form-item>
          <el-input v-model="form.username" placeholder="用户名" size="large" @keyup.enter="submit">
            <template #prefix><el-icon><User /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-form-item>
          <el-input
            v-model="form.password"
            type="password"
            placeholder="密码"
            size="large"
            show-password
            @keyup.enter="submit"
          >
            <template #prefix><el-icon><Lock /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-button type="primary" size="large" style="width: 100%" :loading="loading" @click="submit">
          登 录
        </el-button>
      </el-form>

      <div class="login-accounts">
        <div style="margin-bottom: 8px">
          <el-tag size="small" :type="isMock() ? 'warning' : 'success'" effect="plain">
            {{ isMock() ? '脱机演示（后端未启动）' : '已连接后端' }}
          </el-tag>
          <span v-if="!isMock()" class="mono" style="margin-left: 6px; font-size: 11px">{{ API_BASE }}</span>
        </div>
        <div>演示账号（点一下自动填）：</div>
        <div style="display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px">
          <el-button
            v-for="a in accounts"
            :key="a.username"
            size="small"
            plain
            @click="fill(a)"
          >
            {{ a.role_name }} · {{ a.username }}
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>
