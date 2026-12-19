<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { text } from '../utils/format'
import { UNITS } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const list = ref([])
const materials = ref([])

async function load() {
  loading.value = true
  try {
    const [uc, ms] = await Promise.all([api.unitConversions(), api.materials({})])
    list.value = uc
    materials.value = ms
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
  form.value = { from_unit: '瓶', to_unit: 'mL', factor: '1', material_id: null, remark: '' }
  dialog.value = true
}

function openEdit(r) {
  editing.value = r
  form.value = { from_unit: r.from_unit, to_unit: r.to_unit, factor: String(r.factor), material_id: r.material_id, remark: r.remark || '' }
  dialog.value = true
}

async function submit() {
  if (!form.value.from_unit || !form.value.to_unit) return ElMessage.warning('请选择换算前后单位')
  if (Number(form.value.factor) <= 0) return ElMessage.warning('换算系数必须大于 0')
  submitting.value = true
  try {
    const data = {
      from_unit: form.value.from_unit,
      to_unit: form.value.to_unit,
      factor: String(form.value.factor),
      material_id: form.value.material_id ? Number(form.value.material_id) : null,
      remark: form.value.remark || null
    }
    if (editing.value) {
      await api.updateUnitConversion(editing.value.id, data)
      ElMessage.success('已更新')
    } else {
      await api.createUnitConversion(data)
      ElMessage.success('已添加')
    }
    dialog.value = false
    load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    submitting.value = false
  }
}

async function remove(r) {
  try {
    await ElMessageBox.confirm(`删除「${r.from_unit} → ${r.to_unit}」换算规则？`, '删除确认', { type: 'warning' })
    await api.deleteUnitConversion(r.id)
    ElMessage.success('已删除')
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

function materialName(id) {
  const m = materials.value.find((x) => x.id === id)
  return m ? `${m.code} ${m.name}` : null
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <div style="flex: 1" />
      <el-tooltip :disabled="can('unitConversionWrite')" :content="denyText('unitConversionWrite')">
        <span>
          <el-button type="primary" :disabled="!can('unitConversionWrite')" @click="openCreate">
            <el-icon style="margin-right: 4px"><Plus /></el-icon>添加换算规则
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        计量单位不能隐式换算——「瓶」与「mL」是不同的量，混加等于出错。配置换算规则后，
        系统按物质专属 / 通用两级规则换算，未配置即明确报「单位不兼容」，不猜、不默认。
      </div>
    </div>

    <el-card shadow="never">
      <template #header><span style="font-weight: 600">换算规则（{{ list.length }}）</span></template>
      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column label="源单位" width="100">
          <template #default="{ row }">{{ row.from_unit }}</template>
        </el-table-column>
        <el-table-column label="换算系数" width="140">
          <template #default="{ row }">
            <span class="mono" style="font-weight: 600">× {{ row.factor }}</span>
          </template>
        </el-table-column>
        <el-table-column label="目标单位" width="100">
          <template #default="{ row }">{{ row.to_unit }}</template>
        </el-table-column>
        <el-table-column label="适用物质" min-width="260" show-overflow-tooltip>
          <template #default="{ row }">
            <template v-if="row.material_id">
              <el-tag size="small" type="warning">物质专属</el-tag>
              <span style="margin-left: 6px">{{ materialName(row.material_id) || '#' + row.material_id }}</span>
            </template>
            <el-tag v-else size="small" type="info">通用规则</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="备注" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ text(row.remark) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" :disabled="!can('unitConversionWrite')" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" :disabled="!can('unitConversionWrite')" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialog" :title="editing ? '编辑换算规则' : '添加换算规则'" width="460px">
      <el-form label-width="92px">
        <el-form-item label="源单位">
          <el-select v-model="form.from_unit" filterable allow-create style="width: 100%">
            <el-option v-for="u in UNITS" :key="u" :label="u" :value="u" />
          </el-select>
        </el-form-item>
        <el-form-item label="换算系数">
          <el-input v-model="form.factor" placeholder="如 2（每瓶 2mL）" />
        </el-form-item>
        <el-form-item label="目标单位">
          <el-select v-model="form.to_unit" filterable allow-create style="width: 100%">
            <el-option v-for="u in UNITS" :key="u" :label="u" :value="u" />
          </el-select>
        </el-form-item>
        <el-form-item label="适用物质">
          <el-select v-model="form.material_id" filterable clearable placeholder="留空 = 通用规则" style="width: 100%">
            <el-option v-for="m in materials" :key="m.id" :label="`${m.code} ${m.name}`" :value="m.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="如 130406 每瓶 2mL" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>
