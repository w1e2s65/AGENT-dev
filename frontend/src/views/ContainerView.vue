<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { newRequestId, stockResultMessage, errText } from '../api/client'
import { qty, text, date, daysText } from '../utils/format'
import { CONTAINER_STATUS_NAME, CONTAINER_STATUS_TAG, QTY_STATUS_NAME, QTY_STATUS_TAG } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const list = ref([])
const keyword = ref('')
const status = ref(0)

const dialog = ref(false)
const mode = ref('consume')
const form = ref({})
const submitting = ref(false)

async function load() {
  loading.value = true
  try {
    list.value = await api.containers({ keyword: keyword.value, status: status.value })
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

function open(row, m) {
  mode.value = m
  form.value = {
    id: row.id,
    container_code: row.container_code,
    material_name: row.material_name,
    remaining: row.remaining_quantity,
    unit: row.quantity_unit,
    quantity: 1,
    counted_quantity: Number(row.remaining_quantity),
    purpose: '',
    task: '',
    handled_by: '',
    reason: '',
    opened_shelf_life_days: 30,
    request_id: newRequestId()
  }
  dialog.value = true
}

const blocked = computed(() => {
  const f = form.value
  if (mode.value === 'consume' && Number(f.quantity) > Number(f.remaining)) {
    return `余量不足：当前 ${f.remaining}${f.unit}，需要 ${f.quantity}${f.unit}`
  }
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
    let res
    let okText
    if (mode.value === 'consume') {
      res = await api.stockConsume({
        container_id: f.id,
        quantity: String(f.quantity),
        purpose: f.purpose || null,
        task: f.task || null,
        handled_by: f.handled_by || null,
        request_id: f.request_id
      })
      okText = `已扣减 ${f.quantity}${f.unit}，剩余 ${res?.quantity_after ?? '—'}${f.unit}`
    } else if (mode.value === 'open') {
      res = await api.openContainer(f.id, {
        opened_shelf_life_days: Number(f.opened_shelf_life_days) || null,
        reason: f.reason || null,
        request_id: f.request_id
      })
      okText = `已开瓶，实际使用截止 ${res?.effective_expiry_date ?? '—'}`
    } else {
      res = await api.stockCheck({
        container_id: f.id,
        counted_quantity: Number(f.counted_quantity),
        reason: f.reason || null,
        request_id: f.request_id
      })
      okText = `盘点完成，余量记为 ${f.counted_quantity}${f.unit}`
    }
    const msg = stockResultMessage(res, okText)
    ElMessage[msg.type](msg.text)
    dialog.value = false
    load()
  } catch (e) {
    const d = errText(e)
    if (d.includes('request_id') || d.includes('幂等')) form.value.request_id = newRequestId()
  } finally {
    submitting.value = false
  }
}

async function finish(row) {
  try {
    await ElMessageBox.confirm(`将容器 ${row.container_code} 标记为已耗尽？余量会清零。`, '结束使用', { type: 'warning' })
    await api.finishContainer(row.id)
    ElMessage.success('已标记为耗尽')
    load()
  } catch {
    /* 取消 */
  }
}

const createDialog = ref(false)
const createForm = ref({ batch_id: null, container_code: '', initial_quantity: 100, quantity_unit: 'mL', low_quantity: 10, location: '', remark: '' })
const batchOptions = ref([])

async function openCreate() {
  createForm.value = { batch_id: null, container_code: '', initial_quantity: 100, quantity_unit: 'mL', low_quantity: 10, location: '', remark: '' }
  const bs = await api.batches({})
  batchOptions.value = bs
  createDialog.value = true
}

async function submitCreate() {
  if (!createForm.value.batch_id || !createForm.value.container_code) {
    ElMessage.warning('请选择批次并填写容器编号')
    return
  }
  try {
    await api.createContainer({
      batch_id: Number(createForm.value.batch_id),
      container_code: createForm.value.container_code,
      initial_quantity: String(createForm.value.initial_quantity),
      quantity_unit: createForm.value.quantity_unit,
      low_quantity: String(createForm.value.low_quantity),
      location: createForm.value.location || null,
      remark: createForm.value.remark || null
    })
    ElMessage.success('容器已登记')
    createDialog.value = false
    load()
  } catch {
    /* 拦截器已提示 */
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <el-input
        v-model="keyword"
        placeholder="按容器编号 / 物质 / 批号搜索"
        clearable
        style="width: 280px"
        @keyup.enter="load"
        @clear="load"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-select v-model="status" style="width: 140px" @change="load">
        <el-option label="全部状态" :value="0" />
        <el-option v-for="(v, k) in CONTAINER_STATUS_NAME" :key="k" :label="v" :value="Number(k)" />
      </el-select>
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="reset">重置</el-button>
      <div style="flex: 1" />
      <el-tooltip :disabled="can('containerCreate')" :content="denyText('containerCreate')">
        <span>
          <el-button type="primary" :disabled="!can('containerCreate')" @click="openCreate">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>登记容器
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        容器模式用于大瓶分装（如 100mL 装），按实际用量扣减。开瓶后实际使用截止日 =
        「批次有效期」与「开瓶后有效期」中较早的一个。
      </div>
    </div>

    <div class="card">
      <el-table v-loading="loading" :data="list" size="small" stripe>
        <el-table-column label="容器编号" width="150">
          <template #default="{ row }"><span class="mono">{{ row.container_code }}</span></template>
        </el-table-column>
        <el-table-column label="标准物质" min-width="200">
          <template #default="{ row }">
            <div class="mono">{{ row.material_code }}</div>
            <div class="cell-sub">{{ row.material_name }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="batch_no" label="批号" width="110" />
        <el-table-column label="余量" width="130" align="right">
          <template #default="{ row }">
            <span class="mono">{{ qty(row.remaining_quantity) }}</span>
            <span class="muted" style="margin-left: 4px">{{ row.quantity_unit }}</span>
          </template>
        </el-table-column>
        <el-table-column label="初始量" width="110" align="right">
          <template #default="{ row }">
            <span class="muted">{{ qty(row.initial_quantity) }} {{ row.quantity_unit }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="CONTAINER_STATUS_TAG[row.status] || 'info'">
              {{ row.status_name || CONTAINER_STATUS_NAME[row.status] || '—' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="实际使用截止" width="150">
          <template #default="{ row }">
            <div>{{ date(row.effective_expiry_date) }}</div>
            <div class="cell-sub">批次 {{ date(row.batch_expiry_date) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="开瓶时间" width="150">
          <template #default="{ row }">
            <span v-if="row.opened_at">{{ row.opened_at.slice(0, 16) }}</span>
            <span v-else class="muted">未开封</span>
          </template>
        </el-table-column>
        <el-table-column label="库位" width="110">
          <template #default="{ row }">{{ text(row.location) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="210" fixed="right">
          <template #default="{ row }">
            <el-tooltip :disabled="can('containerOpen')" :content="denyText('containerOpen')">
              <span>
                <button
                  class="link-btn"
                  :disabled="!can('containerOpen') || row.status !== 1"
                  @click="open(row, 'open')"
                >开瓶</button>
              </span>
            </el-tooltip>
            <el-divider direction="vertical" />
            <el-tooltip :disabled="can('stockConsume')" :content="denyText('stockConsume')">
              <span>
                <button
                  class="link-btn"
                  :disabled="!can('stockConsume') || ![1, 2].includes(row.status)"
                  @click="open(row, 'consume')"
                >扣减用量</button>
              </span>
            </el-tooltip>
            <el-divider direction="vertical" />
            <el-tooltip :disabled="can('stockCheck')" :content="denyText('stockCheck')">
              <span><button class="link-btn" :disabled="!can('stockCheck')" @click="open(row, 'check')">盘点</button></span>
            </el-tooltip>
            <el-divider direction="vertical" />
            <el-tooltip :disabled="can('stockAdjust')" :content="denyText('stockAdjust')">
              <span>
                <button class="link-btn text-danger" :disabled="!can('stockAdjust') || row.status === 3" @click="finish(row)">耗尽</button>
              </span>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!loading && !list.length" class="empty">没有符合条件的容器</div>
    </div>

    <el-dialog v-model="dialog" :title="{ consume: '扣减用量', open: '开瓶', check: '容器盘点' }[mode]" width="460px">
      <div class="notice info" style="margin-bottom: 12px">
        <div>
          <span class="mono">{{ form.container_code }}</span>
          <span style="margin-left: 8px">{{ form.material_name }}</span>
          <span class="muted" style="margin-left: 8px">余量 {{ form.remaining }} {{ form.unit }}</span>
        </div>
      </div>
      <el-form label-width="100px" size="small">
        <el-form-item v-if="mode === 'consume'" :label="`用量（${form.unit}）`">
          <el-input-number v-model="form.quantity" :min="0.01" :step="1" :precision="2" />
        </el-form-item>
        <el-form-item v-if="mode === 'check'" :label="`实盘余量（${form.unit}）`">
          <el-input-number v-model="form.counted_quantity" :min="0" :precision="2" />
        </el-form-item>
        <el-form-item v-if="mode === 'open'" label="开瓶后有效期">
          <el-input-number v-model="form.opened_shelf_life_days" :min="1" />
          <span class="muted" style="margin-left: 8px">天（与批次有效期取较早者）</span>
        </el-form-item>
        <el-form-item v-if="mode === 'consume'" label="用途">
          <el-input v-model="form.purpose" placeholder="如：液相色谱仪检定" />
        </el-form-item>
        <el-form-item v-if="mode === 'consume'" label="关联任务">
          <el-input v-model="form.task" placeholder="如：JD-2026-0003" />
        </el-form-item>
        <el-form-item v-if="mode === 'consume'" label="经手人">
          <el-input v-model="form.handled_by" />
        </el-form-item>
        <el-form-item v-if="mode !== 'consume'" label="原因">
          <el-input v-model="form.reason" placeholder="如：检定任务需要 / 月度盘点" />
        </el-form-item>
      </el-form>
      <div v-if="blocked" class="notice danger" style="margin: 0">{{ blocked }}</div>
      <div v-else class="muted" style="font-size: 12px">请求号 {{ String(form.request_id).slice(0, 8) }}…（重试复用，不会重复扣减）</div>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">确认</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="createDialog" title="登记容器" width="460px">
      <el-form label-width="100px" size="small">
        <el-form-item label="所属批次">
          <el-select v-model="createForm.batch_id" filterable placeholder="选择批次" style="width: 100%">
            <el-option
              v-for="b in batchOptions"
              :key="b.id"
              :label="`${b.batch_no} · ${b.material_code || ''} ${b.material_name || ''}`"
              :value="b.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="容器编号">
          <el-input v-model="createForm.container_code" placeholder="如：DEMO-C-002" />
        </el-form-item>
        <el-form-item label="初始量">
          <el-input-number v-model="createForm.initial_quantity" :min="0.01" :precision="2" />
        </el-form-item>
        <el-form-item label="单位">
          <el-select v-model="createForm.quantity_unit" style="width: 120px">
            <el-option label="mL" value="mL" />
            <el-option label="g" value="g" />
            <el-option label="瓶" value="瓶" />
          </el-select>
        </el-form-item>
        <el-form-item label="余量下限">
          <el-input-number v-model="createForm.low_quantity" :min="0" :precision="2" />
        </el-form-item>
        <el-form-item label="库位">
          <el-input v-model="createForm.location" placeholder="如：试剂柜C-01" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="createForm.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" @click="submitCreate">登记</el-button>
      </template>
    </el-dialog>
  </div>
</template>
