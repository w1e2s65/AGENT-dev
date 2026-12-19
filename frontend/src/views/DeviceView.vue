<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { text, date, daysText, diffDays, today } from '../utils/format'
import { STATUS_NAME, STATUS_TAG, VERIFY_NAME, VERIFY_TAG, DATA_SOURCE_NAME, DEVICE_CERT_NAME } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const list = ref([])
const keyword = ref('')

async function load() {
  loading.value = true
  try {
    list.value = await api.devices({})
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const visible = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  if (!k) return list.value
  return list.value.filter((d) =>
    [d.name, d.asset_no, d.model, d.manufacturer, d.serial_no, d.metrology_code, d.location, d.manager]
      .some((x) => (x || '').toLowerCase().includes(k))
  )
})

const days = (d) => (d.next_verification_date ? diffDays(today(), d.next_verification_date) : null)

function calStatus(d) {
  if (!d.next_verification_date) return 'unknown'
  return d.next_verification_date < today() ? 'expired' : 'valid'
}

const dialog = ref(false)
const editing = ref(null)
const form = ref({})
const submitting = ref(false)

function openCreate() {
  editing.value = null
  form.value = {
    name: '', device_type: '检定装置', asset_no: '', metrology_code: '', model: '', manufacturer: '',
    serial_no: '', owner_unit: '杭州市质量计量科学研究院', location: '', manager: '', verify_range: '',
    verification_cycle_months: 12, last_verification_date: '', next_verification_date: '', remark: ''
  }
  dialog.value = true
}

function openEdit(d) {
  editing.value = d
  form.value = {
    name: d.name, device_type: d.device_type, asset_no: d.asset_no, metrology_code: d.metrology_code,
    model: d.model, manufacturer: d.manufacturer, serial_no: d.serial_no, owner_unit: d.owner_unit,
    location: d.location, manager: d.manager, verify_range: d.verify_range,
    verification_cycle_months: d.verification_cycle_months,
    last_verification_date: d.last_verification_date, next_verification_date: d.next_verification_date,
    remark: d.remark || ''
  }
  dialog.value = true
}

async function submit() {
  if (!form.value.name) {
    ElMessage.warning('请填写设备名称')
    return
  }
  submitting.value = true
  try {
    const data = { ...form.value }
    data.verification_cycle_months = Number(data.verification_cycle_months) || null
    data.last_verification_date = data.last_verification_date || null
    data.next_verification_date = data.next_verification_date || null
    if (editing.value) {
      await api.updateDevice(editing.value.id, data)
      ElMessage.success('设备已更新')
    } else {
      await api.createDevice(data)
      ElMessage.success('设备已登记')
    }
    dialog.value = false
    load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    submitting.value = false
  }
}

async function toggle(d) {
  try {
    if (d.status === 1) {
      await ElMessageBox.confirm(`停用设备「${d.name}」？`, '停用设备', { type: 'warning' })
      await api.disableDevice(d.id)
      ElMessage.success('已停用')
    } else {
      await api.enableDevice(d.id)
      ElMessage.success('已启用')
    }
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <el-input v-model="keyword" placeholder="按名称 / 资产号 / 型号 / 负责人搜索" clearable style="width: 300px">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button type="primary" @click="load">查询</el-button>
      <div style="flex: 1" />
      <el-tooltip :disabled="can('deviceWrite')" :content="denyText('deviceWrite')">
        <span>
          <el-button type="primary" :disabled="!can('deviceWrite')" @click="openCreate">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>登记设备
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        配套设备（含计量标准器）参与任务一查：校准/检定日期过期或考核证书过期的设备会直接阻断任务，
        并给出明确原因。校准日期待补录同样视为阻断项。
      </div>
    </div>

    <el-card shadow="never">
      <el-table :data="visible" v-loading="loading" stripe>
        <el-table-column label="设备" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <div style="font-weight: 500">{{ row.name }}</div>
            <div class="cell-sub mono">{{ row.asset_no }}</div>
          </template>
        </el-table-column>
        <el-table-column label="型号 / 厂商" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <div>{{ text(row.model) }}</div>
            <div class="cell-sub">{{ text(row.manufacturer) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="规程" width="130">
          <template #default="{ row }"><span class="mono">{{ text(row.metrology_code) }}</span></template>
        </el-table-column>
        <el-table-column label="校准/检定状态" width="200">
          <template #default="{ row }">
            <el-tag :type="calStatus(row) === 'expired' ? 'danger' : calStatus(row) === 'valid' ? 'success' : 'info'" size="small">
              {{ calStatus(row) === 'expired' ? '已过期' : calStatus(row) === 'valid' ? '有效' : '待补录' }}
            </el-tag>
            <div class="cell-sub">
              {{ row.next_verification_date ? `至 ${row.next_verification_date}` : '无校准日期记录' }}
              <template v-if="days(row) !== null">（{{ daysText(days(row)) }}）</template>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="考核证书" width="170">
          <template #default="{ row }">
            <div class="mono" style="font-size: 12px">{{ text(row.cert_no) }}</div>
            <div class="cell-sub">{{ row.cert_valid_to ? `至 ${row.cert_valid_to}` : '待补录' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="负责人" prop="manager" width="90" />
        <el-table-column label="位置" prop="location" width="110" show-overflow-tooltip />
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="STATUS_TAG[row.status]" size="small">{{ STATUS_NAME[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" :disabled="!can('deviceWrite')" @click="openEdit(row)">编辑</el-button>
            <el-button link :type="row.status === 1 ? 'warning' : 'success'" size="small" :disabled="!can('deviceWrite')" @click="toggle(row)">
              {{ row.status === 1 ? '停用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">暂无设备</div>
        </template>
      </el-table>
    </el-card>

    <el-dialog v-model="dialog" :title="editing ? `编辑设备 ${editing.name}` : '登记配套设备'" width="620px">
      <el-form label-width="110px">
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="设备名称" required><el-input v-model="form.name" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="设备类型"><el-input v-model="form.device_type" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="资产编号"><el-input v-model="form.asset_no" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="检定规程"><el-input v-model="form.metrology_code" placeholder="JJG ..." /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="型号"><el-input v-model="form.model" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="制造商"><el-input v-model="form.manufacturer" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="出厂编号"><el-input v-model="form.serial_no" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="所在位置"><el-input v-model="form.location" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="负责人"><el-input v-model="form.manager" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="检校周期(月)"><el-input-number v-model="form.verification_cycle_months" :min="1" :max="60" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="上次检定日期"><el-date-picker v-model="form.last_verification_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="下次检定日期"><el-date-picker v-model="form.next_verification_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="检定/校准范围"><el-input v-model="form.verify_range" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="备注"><el-input v-model="form.remark" type="textarea" :rows="2" /></el-form-item></el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>
