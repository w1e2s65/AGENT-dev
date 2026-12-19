<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { text } from '../utils/format'
import { STATUS_NAME, STATUS_TAG, VERIFY_NAME, VERIFY_TAG, REQUIREMENT_NAME } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const list = ref([])

async function load() {
  loading.value = true
  try {
    list.value = await api.projects({})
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
  form.value = { code: '', name: '', category: '', description: '', standard_code: '', remark: '' }
  dialog.value = true
}

function openEdit(p) {
  editing.value = p
  form.value = { code: p.code, name: p.name, category: p.category, description: p.description, standard_code: p.standard_code, remark: p.remark }
  dialog.value = true
}

async function submit() {
  if (!form.value.name) {
    ElMessage.warning('请填写项目名称')
    return
  }
  submitting.value = true
  try {
    const data = {
      code: form.value.code || null,
      name: form.value.name,
      category: form.value.category || null,
      description: form.value.description || null,
      standard_code: form.value.standard_code || null,
      remark: form.value.remark || null
    }
    if (editing.value) {
      await api.updateProject(editing.value.id, data)
      ElMessage.success('项目已更新')
    } else {
      await api.createProject(data)
      ElMessage.success('项目已创建')
    }
    dialog.value = false
    load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    submitting.value = false
  }
}

async function toggle(p) {
  try {
    if (p.status === 1) {
      await ElMessageBox.confirm(`停用项目「${p.name}」？停用后不可发起任务核查。`, '停用项目', { type: 'warning' })
      await api.disableProject(p.id)
      ElMessage.success('已停用')
    } else {
      await api.enableProject(p.id)
      ElMessage.success('已启用')
    }
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

async function remove(p) {
  try {
    await ElMessageBox.confirm(`删除项目「${p.name}」？关联的物质/设备配置将一并移除。`, '删除确认', { type: 'warning' })
    await api.deleteProject(p.id)
    ElMessage.success('已删除')
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

function goBrief(p) {
  window.location.hash = `#/task-brief?project=${p.id}`
  window.location.reload()
}

// 物质/设备关联管理
const linkDialog = ref(false)
const linkProject = ref(null)
const linkTab = ref('materials')
const linkMaterials = ref([])
const linkDevices = ref([])
const materials = ref([])
const devices = ref([])
const addMaterial = ref({ material_id: null, requirement_type: 'required', expected_usage: 1, usage_unit: '瓶', concentration_requirement: '', basis: '' })
const addDeviceId = ref(null)

async function openLinks(p) {
  linkProject.value = p
  linkTab.value = 'materials'
  try {
    const [pm, pd, ms, ds] = await Promise.all([
      api.projectMaterials(p.id),
      api.projectDevices(p.id),
      api.materials({}),
      api.devices({})
    ])
    linkMaterials.value = pm
    linkDevices.value = pd
    materials.value = ms
    devices.value = ds
    linkDialog.value = true
  } catch {
    /* 拦截器已提示 */
  }
}

async function submitAddMaterial() {
  if (!addMaterial.value.material_id) {
    ElMessage.warning('请选择物质')
    return
  }
  try {
    await api.addProjectMaterial(linkProject.value.id, {
      material_id: Number(addMaterial.value.material_id),
      requirement_type: addMaterial.value.requirement_type,
      expected_usage: String(addMaterial.value.expected_usage),
      usage_unit: addMaterial.value.usage_unit,
      concentration_requirement: addMaterial.value.concentration_requirement || null,
      basis: addMaterial.value.basis || null
    })
    ElMessage.success('已关联物质')
    addMaterial.value = { material_id: null, requirement_type: 'required', expected_usage: 1, usage_unit: '瓶', concentration_requirement: '', basis: '' }
    linkMaterials.value = await api.projectMaterials(linkProject.value.id)
  } catch {
    /* 拦截器已提示 */
  }
}

async function removeMaterial(pm) {
  try {
    await ElMessageBox.confirm(`移除物质「${pm.material_name || pm.material_id}」？`, '移除确认', { type: 'warning' })
    await api.removeProjectMaterial(linkProject.value.id, pm.material_id)
    linkMaterials.value = await api.projectMaterials(linkProject.value.id)
    ElMessage.success('已移除')
  } catch {
    /* 取消或拦截器已提示 */
  }
}

async function submitAddDevice() {
  if (!addDeviceId.value) {
    ElMessage.warning('请选择设备')
    return
  }
  try {
    await api.addProjectDevice(linkProject.value.id, { device_id: Number(addDeviceId.value) })
    ElMessage.success('已关联设备')
    addDeviceId.value = null
    linkDevices.value = await api.projectDevices(linkProject.value.id)
  } catch {
    /* 拦截器已提示 */
  }
}

async function removeDevice(pd) {
  try {
    await api.removeProjectDevice(linkProject.value.id, pd.device_id)
    linkDevices.value = await api.projectDevices(linkProject.value.id)
    ElMessage.success('已移除')
  } catch {
    /* 拦截器已提示 */
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <div style="flex: 1" />
      <el-button type="primary" @click="goBrief({ id: null })" style="margin-right: 8px">
        <el-icon style="margin-right: 4px"><Checked /></el-icon>任务一查
      </el-button>
      <el-tooltip :disabled="can('projectWrite')" :content="denyText('projectWrite')">
        <span>
          <el-button type="primary" :disabled="!can('projectWrite')" @click="openCreate">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>新增项目
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        检定项目定义「某类检定需要哪些标准物质、多少量、什么浓度，以及配套设备」。
        配置好之后，任务一查即可一键核查任务能否开展。
      </div>
    </div>

    <el-card shadow="never">
      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column label="项目" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <div style="font-weight: 500">{{ row.name }}</div>
            <div class="cell-sub mono">{{ row.code || '—' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="类别" prop="category" width="90" />
        <el-table-column label="检定内容" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">{{ text(row.description) }}</template>
        </el-table-column>
        <el-table-column label="规程" width="140">
          <template #default="{ row }"><span class="mono">{{ text(row.standard_code) }}</span></template>
        </el-table-column>
        <el-table-column label="核验" width="90">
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
        <el-table-column label="操作" width="280" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openLinks(row)">物质/设备</el-button>
            <el-button link type="success" size="small" @click="goBrief(row)">任务一查</el-button>
            <el-button link type="primary" size="small" :disabled="!can('projectWrite')" @click="openEdit(row)">编辑</el-button>
            <el-button link :type="row.status === 1 ? 'warning' : 'success'" size="small" :disabled="!can('projectWrite')" @click="toggle(row)">
              {{ row.status === 1 ? '停用' : '启用' }}
            </el-button>
            <el-button link type="danger" size="small" :disabled="!can('projectWrite')" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">暂无项目</div>
        </template>
      </el-table>
    </el-card>

    <!-- 项目编辑 -->
    <el-dialog v-model="dialog" :title="editing ? `编辑项目 ${editing.name}` : '新增检定项目'" width="480px">
      <el-form label-width="88px">
        <el-form-item label="项目名称" required>
          <el-input v-model="form.name" placeholder="如 气相色谱仪检定" />
        </el-form-item>
        <el-form-item label="项目编号">
          <el-input v-model="form.code" placeholder="如 JJG 700-2016（可空）" />
        </el-form-item>
        <el-form-item label="类别">
          <el-input v-model="form.category" placeholder="如 色谱" />
        </el-form-item>
        <el-form-item label="检定规程">
          <el-input v-model="form.standard_code" placeholder="如 JJG 700-2016" />
        </el-form-item>
        <el-form-item label="检定内容">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="柱效、分离度、检测器灵敏度等" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="1" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">保存</el-button>
      </template>
    </el-dialog>

    <!-- 物质/设备关联 -->
    <el-dialog v-model="linkDialog" :title="`物质与设备配置 — ${linkProject?.name || ''}`" width="860px">
      <el-tabs v-model="linkTab">
        <el-tab-pane label="标准物质" name="materials">
          <el-table :data="linkMaterials" size="small" border>
            <el-table-column label="物质" min-width="180">
              <template #default="{ row }">{{ row.material_name || `#${row.material_id}` }}</template>
            </el-table-column>
            <el-table-column label="需求类型" width="90">
              <template #default="{ row }">{{ REQUIREMENT_NAME[row.requirement_type] || row.requirement_type }}</template>
            </el-table-column>
            <el-table-column label="单次用量" width="100">
              <template #default="{ row }">{{ row.expected_usage }} {{ row.usage_unit }}</template>
            </el-table-column>
            <el-table-column label="浓度要求" min-width="130">
              <template #default="{ row }"><span class="mono">{{ row.concentration_requirement || '—' }}</span></template>
            </el-table-column>
            <el-table-column label="依据" min-width="150" show-overflow-tooltip prop="basis" />
            <el-table-column label="操作" width="80">
              <template #default="{ row }">
                <el-button link type="danger" size="small" :disabled="!can('projectWrite')" @click="removeMaterial(row)">移除</el-button>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="can('projectWrite')" class="card" style="margin-top: 12px; padding: 14px">
            <div style="font-weight: 600; margin-bottom: 10px; font-size: 13px">关联物质</div>
            <div style="display: flex; gap: 8px; flex-wrap: wrap">
              <el-select v-model="addMaterial.material_id" filterable placeholder="选择物质" style="width: 260px">
                <el-option v-for="m in materials" :key="m.id" :label="`${m.code} ${m.name}`" :value="m.id" />
              </el-select>
              <el-select v-model="addMaterial.requirement_type" style="width: 100px">
                <el-option label="必需" value="required" />
                <el-option label="可选" value="optional" />
              </el-select>
              <el-input-number v-model="addMaterial.expected_usage" :min="0.1" :step="1" style="width: 110px" />
              <el-select v-model="addMaterial.usage_unit" style="width: 80px">
                <el-option v-for="u in ['瓶', 'mL', 'g']" :key="u" :label="u" :value="u" />
              </el-select>
              <el-input v-model="addMaterial.concentration_requirement" placeholder="浓度要求（可空）" style="width: 170px" />
              <el-input v-model="addMaterial.basis" placeholder="依据（可空）" style="width: 170px" />
              <el-button type="primary" @click="submitAddMaterial">添加</el-button>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="配套设备" name="devices">
          <el-table :data="linkDevices" size="small" border>
            <el-table-column label="设备" min-width="220">
              <template #default="{ row }">
                {{ devices.find((d) => d.id === row.device_id)?.name || `#${row.device_id}` }}
              </template>
            </el-table-column>
            <el-table-column label="类型" width="110">
              <template #default="{ row }">{{ devices.find((d) => d.id === row.device_id)?.device_type || '—' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="80">
              <template #default="{ row }">
                <el-button link type="danger" size="small" :disabled="!can('projectWrite')" @click="removeDevice(row)">移除</el-button>
              </template>
            </el-table-column>
            <template #empty><div class="empty">未关联设备</div></template>
          </el-table>

          <div v-if="can('projectWrite')" class="card" style="margin-top: 12px; padding: 14px">
            <div style="font-weight: 600; margin-bottom: 10px; font-size: 13px">关联设备</div>
            <div style="display: flex; gap: 8px">
              <el-select v-model="addDeviceId" filterable placeholder="选择设备" style="width: 320px">
                <el-option v-for="d in devices" :key="d.id" :label="d.name" :value="d.id" />
              </el-select>
              <el-button type="primary" @click="submitAddDevice">添加</el-button>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>
  </div>
</template>
