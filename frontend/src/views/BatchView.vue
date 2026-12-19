<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { qty, text, date, daysText, diffDays, today } from '../utils/format'
import { STATUS_NAME, STATUS_TAG, VERIFY_NAME, VERIFY_TAG, DATA_SOURCE_NAME, UNITS } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const router = useRouter()
const loading = ref(false)
const list = ref([])
const keyword = ref('')
const materialFilter = ref(0)

const materials = ref([])

async function load() {
  loading.value = true
  try {
    const [bs, ms] = await Promise.all([api.batches({}), api.materials({})])
    materials.value = ms
    list.value = bs
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const visible = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  return list.value.filter((b) => {
    if (materialFilter.value && b.material_id !== materialFilter.value) return false
    if (!k) return true
    return [b.batch_no, b.material_code, b.material_name].some((x) => (x || '').toLowerCase().includes(k))
  })
})

function reset() {
  keyword.value = ''
  materialFilter.value = 0
}

const days = (b) => (b.expiry_date ? diffDays(today(), b.expiry_date) : null)

const dialog = ref(false)
const editing = ref(null)
const form = ref({})
const submitting = ref(false)

function openCreate() {
  editing.value = null
  form.value = { material_id: null, batch_no: '', certification_date: '', expiry_date: '', remark: '' }
  dialog.value = true
}

function openEdit(b) {
  editing.value = b
  form.value = {
    material_id: b.material_id,
    batch_no: b.batch_no,
    certification_date: b.certification_date,
    expiry_date: b.expiry_date,
    remark: b.remark || ''
  }
  dialog.value = true
}

async function submit() {
  if (!form.value.material_id || !form.value.batch_no) {
    ElMessage.warning('请选择物质并填写批号')
    return
  }
  submitting.value = true
  try {
    const data = {
      material_id: Number(form.value.material_id),
      batch_no: form.value.batch_no,
      certification_date: form.value.certification_date || null,
      expiry_date: form.value.expiry_date || null,
      remark: form.value.remark || null
    }
    if (editing.value) {
      await api.updateBatch(editing.value.id, data)
      ElMessage.success('批次已更新')
    } else {
      await api.createBatch(data)
      ElMessage.success('批次已建档（库存卡为待盘点状态）')
    }
    dialog.value = false
    load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    submitting.value = false
  }
}

async function toggle(b) {
  const toDisable = b.status === 1
  try {
    if (toDisable) {
      await ElMessageBox.confirm(`停用批次 ${b.batch_no} 后不可入库/领用，确认停用？`, '停用批次', { type: 'warning' })
      await api.disableBatch(b.id)
      ElMessage.success('已停用')
    } else {
      await api.enableBatch(b.id)
      ElMessage.success('已启用')
    }
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

async function remove(b) {
  try {
    await ElMessageBox.confirm(`删除批次 ${b.batch_no}？仅无流水的批次可删除。`, '删除确认', { type: 'warning' })
    await api.deleteBatch(b.id)
    ElMessage.success('已删除')
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

function goTrace(b) {
  router.push(`/trace?batch_id=${b.id}`)
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <el-input
        v-model="keyword"
        placeholder="按批号 / 物质搜索"
        clearable
        style="width: 260px"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-select v-model="materialFilter" style="width: 240px" filterable clearable placeholder="按物质筛选">
        <el-option label="全部物质" :value="0" />
        <el-option v-for="m in materials" :key="m.id" :label="`${m.code} ${m.name}`" :value="m.id" />
      </el-select>
      <div style="flex: 1" />
      <el-tooltip :disabled="can('batchWrite')" :content="denyText('batchWrite')">
        <span>
          <el-button type="primary" :disabled="!can('batchWrite')" @click="openCreate">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>新增批次
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        批次是库存的实际载体：入库、领用、报废都发生在批次上。有效期为空的批次视为
        「待补录」，不可用于领用；新建批次自动生成待盘点库存卡，盘点确认后数量才生效。
      </div>
    </div>

    <el-card shadow="never">
      <el-table :data="visible" v-loading="loading" stripe>
        <el-table-column label="批号" width="130">
          <template #default="{ row }"><span class="mono">{{ row.batch_no }}</span></template>
        </el-table-column>
        <el-table-column label="标准物质" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <div>{{ row.material_name }}</div>
            <div class="cell-sub mono">{{ row.material_code }}</div>
          </template>
        </el-table-column>
        <el-table-column label="证书日期" width="110">
          <template #default="{ row }">{{ date(row.certification_date) }}</template>
        </el-table-column>
        <el-table-column label="有效期至" width="180">
          <template #default="{ row }">
            <div :class="days(row) !== null && days(row) < 0 ? 'text-danger' : days(row) !== null && days(row) <= 30 ? 'text-warn' : ''">
              {{ date(row.expiry_date, '待补录') }}
            </div>
            <div class="cell-sub">{{ daysText(days(row)) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="核验状态" width="110">
          <template #default="{ row }">
            <el-tag :type="VERIFY_TAG[row.verification_status] || 'info'" size="small">
              {{ VERIFY_NAME[row.verification_status] || row.verification_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="STATUS_TAG[row.status]" size="small">{{ STATUS_NAME[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="数据来源" width="100">
          <template #default="{ row }">
            <span class="muted">{{ DATA_SOURCE_NAME[row.data_source] || row.data_source || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="备注" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ text(row.remark) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="goTrace(row)">追溯</el-button>
            <el-button link type="primary" size="small" :disabled="!can('batchWrite')" @click="openEdit(row)">编辑</el-button>
            <el-button link :type="row.status === 1 ? 'warning' : 'success'" size="small" :disabled="!can('batchWrite')" @click="toggle(row)">
              {{ row.status === 1 ? '停用' : '启用' }}
            </el-button>
            <el-button link type="danger" size="small" :disabled="!can('batchWrite')" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">暂无批次</div>
        </template>
      </el-table>
    </el-card>

    <el-dialog v-model="dialog" :title="editing ? `编辑批次 ${editing.batch_no}` : '新增批次'" width="480px">
      <el-form label-width="92px">
        <el-form-item label="标准物质" required>
          <el-select v-model="form.material_id" filterable placeholder="选择物质" style="width: 100%" :disabled="!!editing">
            <el-option v-for="m in materials" :key="m.id" :label="`${m.code} ${m.name}`" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="批号" required>
          <el-input v-model="form.batch_no" placeholder="如 2506" />
        </el-form-item>
        <el-form-item label="证书日期">
          <el-date-picker v-model="form.certification_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" placeholder="选填" />
        </el-form-item>
        <el-form-item label="有效期至">
          <el-date-picker v-model="form.expiry_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" placeholder="空 = 待补录（不可领用）" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="选填" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>
