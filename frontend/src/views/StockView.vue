<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { newRequestId, stockResultMessage, errText } from '../api/client'
import { qty, text, date, daysText, stockText } from '../utils/format'
import { QTY_STATUS_NAME, QTY_STATUS_TAG, TRACKING_NAME, VERIFY_NAME, VERIFY_TAG } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const list = ref([])
const keyword = ref('')
const onlyPending = ref(false)

const visible = computed(() =>
  onlyPending.value ? list.value.filter((r) => r.quantity_status === 'pending_count') : list.value
)

// 写操作弹窗：五种动作共用一个表单
const dialog = ref(false)
const mode = ref('in')
const form = ref({})
const submitting = ref(false)

const MODES = {
  in: { title: '入库', perm: 'stockIn', needQty: true },
  out: { title: '领用出库', perm: 'stockOut', needQty: true },
  check: { title: '盘点确认', perm: 'stockCheck', needQty: true },
  scrap: { title: '报废', perm: 'stockScrap', needQty: true },
  adjust: { title: '库存调整', perm: 'stockAdjust', needQty: true }
}

async function load() {
  loading.value = true
  try {
    list.value = await api.stock({ keyword: keyword.value })
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function reset() {
  keyword.value = ''
  onlyPending.value = false
  load()
}

function open(row, m) {
  mode.value = m
  // 幂等键在「打开弹窗」时生成：同一次业务操作重试复用同一个
  form.value = {
    batch_id: row.batch_id,
    batch_no: row.batch_no,
    material_name: row.material_name,
    current: row.quantity,
    unit: '瓶',
    quantity: 1,
    counted_quantity: row.quantity_status === 'pending_count' ? 0 : row.quantity,
    new_quantity: row.quantity,
    purpose: '',
    task: '',
    handled_by: '',
    reason: '',
    min_quantity: row.min_quantity,
    location: row.location || '',
    request_id: newRequestId()
  }
  dialog.value = true
}

const blocked = computed(() => {
  const m = mode.value
  const r = form.value
  if (m === 'out') {
    if (r.current !== undefined && Number(r.quantity) > Number(r.current)) return `库存不足：当前 ${r.current} 瓶，需要 ${r.quantity} 瓶`
  }
  if ((m === 'scrap' || m === 'adjust') && !r.reason) return '原因必填'
  if (m === 'check' && r.counted_quantity === '' || (m === 'check' && r.counted_quantity === null)) return '请填写实盘数量'
  return ''
})

async function submit() {
  if (blocked.value) {
    ElMessage.warning(blocked.value)
    return
  }
  submitting.value = true
  try {
    const f = form.value
    const base = { batch_id: f.batch_id, request_id: f.request_id }
    let res
    let okText
    if (mode.value === 'in') {
      res = await api.stockIn({ ...base, quantity: Number(f.quantity), purpose: f.purpose || null, handled_by: f.handled_by || null })
      okText = `已入库 ${f.quantity} 瓶`
    } else if (mode.value === 'out') {
      res = await api.stockOut({ ...base, quantity: Number(f.quantity), purpose: f.purpose || null, task: f.task || null, handled_by: f.handled_by || null })
      okText = `已领用 ${f.quantity} 瓶，剩余 ${res?.quantity_after ?? '—'} 瓶`
    } else if (mode.value === 'check') {
      res = await api.stockCheck({
        ...base,
        counted_quantity: Number(f.counted_quantity),
        reason: f.reason || null,
        min_quantity: f.min_quantity === '' || f.min_quantity === null ? null : Number(f.min_quantity),
        location: f.location || null
      })
      okText = `盘点完成，库存记为 ${f.counted_quantity} 瓶`
    } else if (mode.value === 'scrap') {
      res = await api.stockScrap({ ...base, quantity: Number(f.quantity), reason: f.reason })
      okText = `已报废 ${f.quantity} 瓶`
    } else {
      res = await api.stockAdjust({ ...base, new_quantity: Number(f.new_quantity), reason: f.reason })
      okText = `库存已调整为 ${f.new_quantity} 瓶`
    }
    const msg = stockResultMessage(res, okText)
    ElMessage[msg.type](msg.text)
    dialog.value = false
    load()
  } catch (e) {
    // 幂等冲突时换新 request_id 才能重提
    const d = errText(e)
    if (d.includes('request_id') || d.includes('幂等')) form.value.request_id = newRequestId()
  } finally {
    submitting.value = false
  }
}

async function setThreshold(row) {
  try {
    const { value } = await ElMessageBox.prompt(
      `为批次 ${row.batch_no} 设置低库存下限（瓶），留空表示不启用`,
      '低库存下限',
      { inputValue: row.min_quantity ?? '', inputPattern: /^(\d+(\.\d+)?)?$/, inputErrorMessage: '请输入非负数' }
    )
    await api.stockThreshold(row.batch_id, value === '' ? null : Number(value))
    ElMessage.success('已保存')
    load()
  } catch {
    /* 取消 */
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <el-input
        v-model="keyword"
        placeholder="按批号 / 物质编号 / 名称 / 库位搜索"
        clearable
        style="width: 300px"
        @keyup.enter="load"
        @clear="load"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-checkbox v-model="onlyPending" @change="load">只看待盘点</el-checkbox>
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="reset">重置</el-button>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        「待盘点」表示数量未知，不等于 0 也不等于缺货，必须先盘点确认才能领用。
        容器明细模式的批次请到「单瓶余量」页操作。
      </div>
    </div>

    <div class="card">
      <el-table v-loading="loading" :data="visible" size="small" stripe>
        <el-table-column label="标准物质" min-width="200">
          <template #default="{ row }">
            <div class="mono">{{ row.material_code }}</div>
            <div class="cell-sub">{{ row.material_name }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="batch_no" label="批号" width="130" />
        <el-table-column label="库存" width="130" align="right">
          <template #default="{ row }">
            <span :class="row.quantity_status === 'pending_count' ? 'text-warn' : 'mono'">
              {{ stockText(row) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="下限" width="80" align="right">
          <template #default="{ row }">
            <span class="muted">{{ row.min_quantity === null || row.min_quantity === undefined ? '未设' : qty(row.min_quantity) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="库位" width="120">
          <template #default="{ row }">{{ text(row.location) }}</template>
        </el-table-column>
        <el-table-column label="有效期" width="150">
          <template #default="{ row }">
            <div>{{ date(row.expiry_date) }}</div>
            <el-tag size="small" :type="daysText(row.days_to_expiry).type" effect="plain">
              {{ daysText(row.days_to_expiry).text }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="盘点状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="QTY_STATUS_TAG[row.quantity_status] || 'info'">
              {{ QTY_STATUS_NAME[row.quantity_status] || row.quantity_status || '—' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="核验" width="110">
          <template #default="{ row }">
            <el-tag size="small" :type="VERIFY_TAG[row.verification_status] || 'info'">
              {{ VERIFY_NAME[row.verification_status] || row.verification_status || '—' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="模式" width="90">
          <template #default="{ row }">
            <span class="muted">{{ TRACKING_NAME[row.tracking_mode] || row.tracking_mode || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="250" fixed="right">
          <template #default="{ row }">
            <template v-if="row.tracking_mode === 'container'">
              <span class="muted">容器模式，见「单瓶余量」</span>
            </template>
            <template v-else>
              <el-tooltip :disabled="can('stockIn')" :content="denyText('stockIn')">
                <span><button class="link-btn" :disabled="!can('stockIn')" @click="open(row, 'in')">入库</button></span>
              </el-tooltip>
              <el-divider direction="vertical" />
              <el-tooltip :disabled="can('stockOut')" :content="denyText('stockOut')">
                <span><button class="link-btn" :disabled="!can('stockOut')" @click="open(row, 'out')">领用</button></span>
              </el-tooltip>
              <el-divider direction="vertical" />
              <el-tooltip :disabled="can('stockCheck')" :content="denyText('stockCheck')">
                <span><button class="link-btn" :disabled="!can('stockCheck')" @click="open(row, 'check')">盘点</button></span>
              </el-tooltip>
              <el-divider direction="vertical" />
              <el-tooltip :disabled="can('stockScrap')" :content="denyText('stockScrap')">
                <span><button class="link-btn text-danger" :disabled="!can('stockScrap')" @click="open(row, 'scrap')">报废</button></span>
              </el-tooltip>
              <el-divider direction="vertical" />
              <el-tooltip :disabled="can('stockAdjust')" :content="denyText('stockAdjust')">
                <span><button class="link-btn" :disabled="!can('stockAdjust')" @click="open(row, 'adjust')">调整</button></span>
              </el-tooltip>
              <el-divider direction="vertical" />
              <el-tooltip :disabled="can('stockThreshold')" :content="denyText('stockThreshold')">
                <span><button class="link-btn" :disabled="!can('stockThreshold')" @click="setThreshold(row)">下限</button></span>
              </el-tooltip>
            </template>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!loading && !visible.length" class="empty">没有符合条件的库存记录</div>
    </div>

    <el-dialog v-model="dialog" :title="MODES[mode].title" width="480px">
      <div class="notice info" style="margin-bottom: 12px">
        <div>
          <span class="mono">{{ form.batch_no }}</span>
          <span style="margin-left: 8px">{{ form.material_name }}</span>
          <span class="muted" style="margin-left: 8px">当前 {{ form.current }} 瓶</span>
        </div>
      </div>

      <el-form label-width="92px" size="small">
        <el-form-item v-if="mode === 'in' || mode === 'out' || mode === 'scrap'" label="数量（瓶）">
          <el-input-number v-model="form.quantity" :min="1" :max="mode === 'in' ? 9999 : Math.max(1, Number(form.current) || 1)" />
        </el-form-item>
        <el-form-item v-if="mode === 'check'" label="实盘数量">
          <el-input-number v-model="form.counted_quantity" :min="0" />
        </el-form-item>
        <el-form-item v-if="mode === 'adjust'" label="调整后数量">
          <el-input-number v-model="form.new_quantity" :min="0" />
        </el-form-item>
        <el-form-item v-if="mode === 'in' || mode === 'out'" label="用途">
          <el-input v-model="form.purpose" placeholder="如：气相色谱仪检定" />
        </el-form-item>
        <el-form-item v-if="mode === 'out'" label="关联任务">
          <el-input v-model="form.task" placeholder="如：JD-2026-0001" />
        </el-form-item>
        <el-form-item v-if="mode === 'in' || mode === 'out'" label="经手人">
          <el-input v-model="form.handled_by" placeholder="实际领用/入库的人" />
        </el-form-item>
        <el-form-item v-if="mode === 'check'" label="库位">
          <el-input v-model="form.location" placeholder="如：试剂柜A-01" />
        </el-form-item>
        <el-form-item v-if="mode === 'check'" label="低库存下限">
          <el-input v-model="form.min_quantity" placeholder="可留空" />
        </el-form-item>
        <el-form-item v-if="mode === 'check' || mode === 'scrap' || mode === 'adjust'" label="原因">
          <el-input v-model="form.reason" :placeholder="mode === 'scrap' ? '报废原因必填' : '如：月度盘点'" />
        </el-form-item>
      </el-form>

      <div v-if="blocked" class="notice danger" style="margin: 0">{{ blocked }}</div>
      <div v-else class="muted" style="font-size: 12px">请求号 {{ String(form.request_id).slice(0, 8) }}…（重试会复用，不会重复扣减）</div>

      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">确认{{ MODES[mode].title }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>
