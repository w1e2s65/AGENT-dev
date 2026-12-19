<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api'
import { qty, text, datetime } from '../utils/format'
import { CHANGE_TYPE_NAME, CHANGE_TYPE_TAG, QTY_STATUS_NAME } from '../utils/dict'

const loading = ref(false)
const list = ref([])
const keyword = ref('')
const changeType = ref(0)
const batchId = ref(null)

async function load() {
  loading.value = true
  try {
    list.value = await api.stockLogs({
      batch_id: batchId.value || undefined,
      limit: 200
    })
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

/** 前端按关键词/类型再筛一遍（mock 与真实库口径一致） */
const visible = ref([])
function applyFilter() {
  const k = keyword.value.trim().toLowerCase()
  visible.value = list.value.filter((l) => {
    if (changeType.value && l.change_type !== changeType.value) return false
    if (!k) return true
    return [l.material_name, l.batch_no, l.operator, l.handled_by, l.purpose, l.task, l.reason]
      .some((x) => (x || '').toLowerCase().includes(k))
  })
}

function reset() {
  keyword.value = ''
  changeType.value = 0
  batchId.value = null
  load()
}

function changeColor(t) {
  return { 1: '', 2: '', 3: '', 4: '', 5: '', 6: '' }[t] ?? ''
}

onMounted(async () => {
  await load()
  applyFilter()
})
</script>

<template>
  <div>
    <div class="toolbar">
      <el-input
        v-model="keyword"
        placeholder="按物质 / 批号 / 经手人 / 任务号搜索"
        clearable
        style="width: 300px"
        @keyup.enter="applyFilter"
        @clear="applyFilter"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-select v-model="changeType" style="width: 150px" @change="applyFilter">
        <el-option label="全部类型" :value="0" />
        <el-option v-for="(v, k) in CHANGE_TYPE_NAME" :key="k" :label="v" :value="Number(k)" />
      </el-select>
      <el-button type="primary" @click="applyFilter">查询</el-button>
      <el-button @click="reset">重置</el-button>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        全部库存变动留痕：入库、领用·使用、报废、调整、盘点、开瓶六类流水；每条记录
        变动前后数量，供审计与消耗统计使用。数据源 demo 的记录不参与真实库统计口径。
      </div>
    </div>

    <el-card shadow="never">
      <el-table :data="visible" v-loading="loading" stripe size="default">
        <el-table-column label="时间" width="165">
          <template #default="{ row }">{{ datetime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="类型" width="110">
          <template #default="{ row }">
            <el-tag :type="CHANGE_TYPE_TAG[row.change_type]" size="small">{{ CHANGE_TYPE_NAME[row.change_type] || '—' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="material_name" label="标准物质" min-width="200" show-overflow-tooltip />
        <el-table-column prop="batch_no" label="批号" width="110">
          <template #default="{ row }"><span class="mono">{{ row.batch_no }}</span></template>
        </el-table-column>
        <el-table-column label="数量" width="120">
          <template #default="{ row }">
            <span :class="row.change_type === 2 ? 'text-danger' : row.change_type === 1 ? 'text-ok' : ''">
              {{ row.change_type === 2 ? '-' : row.change_type === 1 ? '+' : '' }}{{ qty(row.quantity) }} {{ text(row.quantity_unit, '') }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="变动前 → 后" width="130">
          <template #default="{ row }">
            <span class="mono muted">{{ qty(row.before_quantity) }} → {{ qty(row.after_quantity) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="operator" label="账号" width="100" />
        <el-table-column prop="handled_by" label="经手人" width="90">
          <template #default="{ row }">{{ text(row.handled_by) }}</template>
        </el-table-column>
        <el-table-column label="用途 / 原因 / 任务" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.purpose">{{ row.purpose }}</span>
            <span v-if="row.reason" class="muted">{{ row.purpose ? '｜' : '' }}{{ row.reason }}</span>
            <span v-if="row.task" class="mono" style="margin-left: 6px">{{ row.task }}</span>
            <span v-if="!row.purpose && !row.reason && !row.task" class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="容器" width="110">
          <template #default="{ row }">
            <span v-if="row.container_id" class="mono">#{{ row.container_id }}</span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">暂无流水记录</div>
        </template>
      </el-table>
      <div class="muted" style="margin-top: 10px; font-size: 12px">
        共 {{ visible.length }} 条{{ changeColor(0) }}
      </div>
    </el-card>
  </div>
</template>
