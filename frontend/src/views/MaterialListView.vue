<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { stdValue, text, date } from '../utils/format'
import { VERIFY_NAME, VERIFY_TAG, STATUS_NAME, STATUS_TAG, DATA_SOURCE_NAME } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const router = useRouter()
const loading = ref(false)
const list = ref([])
const keyword = ref('')
const status = ref(0)

async function load() {
  loading.value = true
  try {
    list.value = await api.materials({ keyword: keyword.value, status: status.value })
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function reset() {
  keyword.value = ''
  status.value = 0
  load()
}

async function toggleStatus(row) {
  const act = row.status === 1 ? 'disableMaterial' : 'enableMaterial'
  const verb = row.status === 1 ? '停用' : '启用'
  try {
    await ElMessageBox.confirm(
      row.status === 1
        ? `停用「${row.name}」后不再参与领用，历史数据保留。确定停用？`
        : `恢复「${row.name}」为在用状态？`,
      `${verb}标准物质`,
      { type: 'warning' }
    )
    await api[act](row.id)
    ElMessage.success(`已${verb}`)
    load()
  } catch {
    /* 取消 */
  }
}

async function remove(row) {
  try {
    await ElMessageBox.confirm(
      `删除「${row.name}」？只有还没建过批次的物质才能删除，用过的请改用停用。`,
      '删除标准物质',
      { type: 'error', confirmButtonText: '删除' }
    )
    await api.deleteMaterial(row.id)
    ElMessage.success('已删除')
    load()
  } catch {
    /* 取消或 409 已提示 */
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <el-input
        v-model="keyword"
        placeholder="按编号 / 名称 / CAS 搜索"
        clearable
        style="width: 280px"
        @keyup.enter="load"
        @clear="load"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-select v-model="status" style="width: 130px" @change="load">
        <el-option label="全部状态" :value="0" />
        <el-option label="在用" :value="1" />
        <el-option label="停用" :value="2" />
      </el-select>
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="reset">重置</el-button>
      <div style="flex: 1" />
      <el-tooltip :disabled="can('materialWrite')" :content="denyText('materialWrite')">
        <span>
          <el-button type="primary" :disabled="!can('materialWrite')" @click="router.push('/materials/create')">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>新增标准物质
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="card">
      <el-table v-loading="loading" :data="list" size="small" stripe>
        <el-table-column label="标准物质编号" width="150">
          <template #default="{ row }">
            <button class="link-btn mono" @click="router.push(`/materials/${row.id}`)">{{ row.code || '—' }}</button>
          </template>
        </el-table-column>
        <el-table-column label="名称" min-width="200">
          <template #default="{ row }">
            <div>{{ row.name }}</div>
            <div v-if="row.name_en" class="cell-sub">{{ row.name_en }}</div>
          </template>
        </el-table-column>
        <el-table-column label="标准值" width="150">
          <template #default="{ row }">
            <span v-if="row.standard_value !== null && row.standard_value !== undefined">
              <span class="mono">{{ stdValue(row.standard_value) }}</span>
              <span class="muted" style="margin-left: 4px">{{ row.value_unit || '' }}</span>
            </span>
            <el-tag v-else size="small" type="warning">多组分</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="不确定度" width="120">
          <template #default="{ row }">
            <span v-if="row.rel_uncertainty" class="mono">{{ stdValue(row.rel_uncertainty) }}%</span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="研制单位" min-width="160">
          <template #default="{ row }">{{ text(row.producer) }}</template>
        </el-table-column>
        <el-table-column label="包装规格" width="110">
          <template #default="{ row }">{{ text(row.pack_spec) }}</template>
        </el-table-column>
        <el-table-column label="核验状态" width="120">
          <template #default="{ row }">
            <el-tag size="small" :type="VERIFY_TAG[row.verification_status] || 'info'">
              {{ VERIFY_NAME[row.verification_status] || row.verification_status || '—' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="90">
          <template #default="{ row }">
            <span class="muted">{{ DATA_SOURCE_NAME[row.data_source] || row.data_source || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="STATUS_TAG[row.status] || 'info'">
              {{ STATUS_NAME[row.status] || '—' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <button class="link-btn" @click="router.push(`/materials/${row.id}`)">详情</button>
            <template v-if="can('materialWrite')">
              <el-divider direction="vertical" />
              <button class="link-btn" @click="router.push(`/materials/${row.id}/edit`)">编辑</button>
              <el-divider direction="vertical" />
              <button class="link-btn" @click="toggleStatus(row)">{{ row.status === 1 ? '停用' : '启用' }}</button>
              <el-divider direction="vertical" />
              <button class="link-btn text-danger" @click="remove(row)">删除</button>
            </template>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!loading && !list.length" class="empty">没有符合条件的标准物质</div>
    </div>
  </div>
</template>
