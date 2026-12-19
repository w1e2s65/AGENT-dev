<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { mode, backendOnline, isMock, setMode, probeBackend, resetMock, API_BASE } from './api'
import { TOKEN_KEY, USER_KEY } from './api/client'
import { ROLE, ROLE_NAME, ROLE_TAG } from './utils/dict'

const route = useRoute()
const router = useRouter()

const user = computed(() => {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null')
  } catch {
    return null
  }
})

const isAdmin = computed(() => user.value?.role === ROLE.ADMIN)

/** 按分组折叠菜单；管理员专属页对非管理员隐藏 */
const navGroups = computed(() => {
  const list = router
    .getRoutes()
    .filter((r) => r.meta?.title && !r.meta.hidden && !r.meta.public)
    .filter((r) => !r.meta.adminOnly || isAdmin.value)
    .sort((a, b) => (a.meta.order ?? 99) - (b.meta.order ?? 99))
  const groups = []
  for (const r of list) {
    const g = r.meta.group || '其他'
    let item = groups.find((x) => x.name === g)
    if (!item) {
      item = { name: g, items: [] }
      groups.push(item)
    }
    item.items.push(r)
  }
  return groups
})

const currentTitle = computed(() => route.meta.title || '')

const modeLabel = computed(() => {
  if (mode.value === 'real') return backendOnline.value ? '已连接后端' : '后端连不上'
  if (mode.value === 'mock') return '脱机演示'
  return backendOnline.value ? '已连接后端' : '脱机演示'
})

const modeTagType = computed(() => (isMock() ? 'warning' : 'success'))

function logout() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
  ElMessage.success('已退出登录')
  router.push('/login')
}

async function handleReset() {
  try {
    await ElMessageBox.confirm('将清空脱机演示数据并恢复到初始状态，确定继续？', '重置演示数据', {
      type: 'warning',
      confirmButtonText: '重置',
      cancelButtonText: '取消'
    })
    resetMock()
    ElMessage.success('演示数据已重置')
    setTimeout(() => location.reload(), 300)
  } catch {
    /* 取消 */
  }
}

async function switchMode(m) {
  if (m === 'real' && !backendOnline.value) {
    const ok = await probeBackend()
    if (!ok) {
      ElMessage.warning(`连不上后端 ${API_BASE}，请确认后端已启动（演示环境端口 8002）`)
      return
    }
  }
  setMode(m)
  ElMessage.success(m === 'mock' ? '已切到脱机演示' : m === 'real' ? '已切到真实后端' : '已切到自动探测')
  setTimeout(() => location.reload(), 300)
}
</script>

<template>
  <div v-if="route.meta.public" class="full-page">
    <router-view />
  </div>

  <div v-else class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-title">标准物质智能管理系统</div>
        <div class="brand-sub">杭州市质量计量科学研究院</div>
      </div>

      <nav class="nav">
        <div v-for="g in navGroups" :key="g.name" class="nav-group">
          <div class="nav-group-title">{{ g.name }}</div>
          <router-link
            v-for="r in g.items"
            :key="r.path"
            :to="r.path"
            class="nav-item"
            :class="{ active: route.path === r.path || (r.path !== '/dashboard' && route.path.startsWith(r.path + '/')) }"
          >
            <el-icon><component :is="r.meta.icon" /></el-icon>
            <span>{{ r.meta.title }}</span>
          </router-link>
        </div>
      </nav>

      <div class="sidebar-foot">
        <el-tag size="small" :type="modeTagType" effect="plain">{{ modeLabel }}</el-tag>
        <div class="sidebar-foot-sub">{{ isMock() ? '后端未启动，用演示数据' : API_BASE }}</div>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <div class="topbar-title">{{ currentTitle }}</div>
        <div class="topbar-right">
          <el-dropdown trigger="click" @command="switchMode">
            <el-button size="small" text>
              数据源：{{ modeLabel }}
              <el-icon style="margin-left: 4px"><ArrowDown /></el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="auto">自动探测（推荐）</el-dropdown-item>
                <el-dropdown-item command="real">强制连后端</el-dropdown-item>
                <el-dropdown-item command="mock">强制脱机演示</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>

          <el-button v-if="isMock()" size="small" text @click="handleReset">重置演示数据</el-button>

          <div v-if="user" class="user-chip">
            <el-icon><User /></el-icon>
            <span>{{ user.real_name || user.username }}</span>
            <el-tag size="small" :type="ROLE_TAG[user.role] || 'info'" effect="plain">
              {{ user.role_name || ROLE_NAME[user.role] }}
            </el-tag>
          </div>
          <el-button size="small" text type="danger" @click="logout">退出</el-button>
        </div>
      </header>

      <main class="content">
        <router-view />
      </main>
    </div>
  </div>
</template>

<style scoped>
.full-page { height: 100%; }
.nav-group { margin-bottom: 10px; }
.nav-group-title {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.4);
  padding: 6px 16px 4px;
  letter-spacing: 1px;
}
.sidebar-foot-sub {
  margin-top: 6px;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.45);
  word-break: break-all;
}
</style>
