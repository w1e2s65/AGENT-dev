<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { text, datetime } from '../utils/format'
import { ROLE_NAME, ROLE_TAG, STATUS_NAME, STATUS_TAG } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const list = ref([])

async function load() {
  loading.value = true
  try {
    list.value = await api.users({})
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const dialog = ref(false)
const editing = ref(null)
const form = ref({})
const submitting = ref(false)

function openCreate() {
  editing.value = null
  form.value = { username: '', real_name: '', role: 2, password: '' }
  dialog.value = true
}

function openEdit(u) {
  editing.value = u
  form.value = { username: u.username, real_name: u.real_name, role: u.role, password: '' }
  dialog.value = true
}

async function submit() {
  if (!form.value.username) return ElMessage.warning('请填写登录名')
  if (!editing.value && !form.value.password) return ElMessage.warning('请设置初始密码')
  submitting.value = true
  try {
    if (editing.value) {
      const data = { username: form.value.username, real_name: form.value.real_name, role: form.value.role }
      await api.updateUser(editing.value.id, data)
      ElMessage.success('用户已更新')
    } else {
      await api.createUser({ ...form.value })
      ElMessage.success('用户已创建')
    }
    dialog.value = false
    load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    submitting.value = false
  }
}

async function toggle(u) {
  try {
    if (u.status === 1) {
      await ElMessageBox.confirm(`停用用户「${u.username}」？停用后无法登录。`, '停用用户', { type: 'warning' })
      await api.disableUser(u.id)
      ElMessage.success('已停用')
    } else {
      await api.enableUser(u.id)
      ElMessage.success('已启用')
    }
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

async function resetPwd(u) {
  try {
    const { value } = await ElMessageBox.prompt(`为「${u.username}」设置新密码`, '重置密码', {
      inputValidator: (v) => (v && v.length >= 6 ? true : '至少 6 位')
    })
    await api.resetPassword(u.id, { new_password: value })
    ElMessage.success('密码已重置')
  } catch {
    /* 取消或拦截器已提示 */
  }
}

const ROLE_DESC = {
  1: '全部功能：档案维护、库存盘点/报废/调整、用户管理、审计、预警处理',
  2: '入库、领用、开瓶、使用记录、证书上传；档案与用户管理不可用',
  3: '只读查询；写操作按钮置灰，后端同时拦截 403'
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <div style="flex: 1" />
      <el-tooltip :disabled="can('userManage')" :content="denyText('userManage')">
        <span>
          <el-button type="primary" :disabled="!can('userManage')" @click="openCreate">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>新增用户
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        三级角色模型：管理员（1）> 操作员（2）> 查询员（3）。前端按角色置灰按钮，
        后端 require_roles 二次拦截，双保险防 403。演示场景 8：guest 出库被拒，xiaowang 出库成功。
      </div>
    </div>

    <el-card shadow="never">
      <template #header><span style="font-weight: 600">角色权限说明</span></template>
      <div class="stat-grid">
        <div class="stat danger">
          <div class="stat-label">管理员（role=1）</div>
          <div class="stat-hint" style="margin-top: 8px">{{ ROLE_DESC[1] }}</div>
        </div>
        <div class="stat warn">
          <div class="stat-label">操作员（role=2）</div>
          <div class="stat-hint" style="margin-top: 8px">{{ ROLE_DESC[2] }}</div>
        </div>
        <div class="stat">
          <div class="stat-label">查询员（role=3）</div>
          <div class="stat-hint" style="margin-top: 8px">{{ ROLE_DESC[3] }}</div>
        </div>
      </div>
    </el-card>

    <el-card shadow="never" style="margin-top: 16px">
      <template #header><span style="font-weight: 600">用户列表（{{ list.length }}）</span></template>
      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column label="登录名" width="130">
          <template #default="{ row }"><span class="mono">{{ row.username }}</span></template>
        </el-table-column>
        <el-table-column label="姓名" width="120">
          <template #default="{ row }">{{ text(row.real_name) }}</template>
        </el-table-column>
        <el-table-column label="角色" width="110">
          <template #default="{ row }">
            <el-tag :type="ROLE_TAG[row.role]" size="small">{{ ROLE_NAME[row.role] || row.role }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="STATUS_TAG[row.status]" size="small">{{ STATUS_NAME[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="最近登录" width="165">
          <template #default="{ row }">{{ row.last_login_at ? datetime(row.last_login_at) : '从未登录' }}</template>
        </el-table-column>
        <el-table-column label="创建时间" width="165">
          <template #default="{ row }">{{ datetime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" :disabled="!can('userManage')" @click="openEdit(row)">编辑</el-button>
            <el-button link type="warning" size="small" :disabled="!can('userManage')" @click="resetPwd(row)">重置密码</el-button>
            <el-button link :type="row.status === 1 ? 'danger' : 'success'" size="small" :disabled="!can('userManage')" @click="toggle(row)">
              {{ row.status === 1 ? '停用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialog" :title="editing ? `编辑用户 ${editing.username}` : '新增用户'" width="440px">
      <el-form label-width="92px">
        <el-form-item label="登录名" required>
          <el-input v-model="form.username" :disabled="!!editing" placeholder="如 xiaoli" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="form.real_name" placeholder="如 小李" />
        </el-form-item>
        <el-form-item label="角色" required>
          <el-select v-model="form.role" style="width: 100%">
            <el-option label="管理员" :value="1" />
            <el-option label="操作员" :value="2" />
            <el-option label="查询员" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="!editing" label="初始密码" required>
          <el-input v-model="form.password" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>
