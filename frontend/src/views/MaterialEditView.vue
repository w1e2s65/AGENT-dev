<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../api'
import { errText } from '../api/client'
import { UNITS } from '../utils/dict'

const route = useRoute()
const router = useRouter()
const saving = ref(false)
const loading = ref(false)

const isEdit = computed(() => !!route.params.id)

const form = ref({
  code: '',
  name: '',
  name_en: '',
  cas_no: '',
  standard_value: '',
  value_unit: '',
  rel_uncertainty: '',
  uncertainty_note: '',
  category: '',
  producer: '',
  producer_phone: '',
  pack_spec: '',
  storage_condition: '',
  usage_note: '',
  min_sample_amount: '',
  traceability_info: '',
  hazard_note: '',
  remark: '',
  min_stock_quantity: '',
  min_stock_unit: '瓶',
  purchase_unit: '瓶',
  purchase_pack_size: '1',
  opened_shelf_life_days: null,
  verification_status: 'pending',
  data_source: 'manual'
})

async function load() {
  if (!isEdit.value) return
  loading.value = true
  try {
    const m = await api.material(route.params.id)
    Object.keys(form.value).forEach((k) => {
      if (m[k] !== undefined) form.value[k] = m[k]
    })
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (!form.value.name) {
    ElMessage.warning('中文名称必填')
    return
  }
  saving.value = true
  try {
    // 空字符串转 null，避免后端把空串当有效值
    const payload = {}
    for (const [k, v] of Object.entries(form.value)) {
      payload[k] = v === '' ? null : v
    }
    payload.name = form.value.name

    if (isEdit.value) {
      await api.updateMaterial(route.params.id, payload)
      ElMessage.success('档案已更新')
      router.push(`/materials/${route.params.id}`)
    } else {
      const res = await api.createMaterial(payload)
      ElMessage.success('档案已创建')
      router.push(`/materials/${res.id}`)
    }
  } catch (e) {
    ElMessage.error(errText(e))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div v-loading="loading">
    <div class="toolbar">
      <el-button @click="router.back()">
        <el-icon style="margin-right: 4px"><ArrowLeft /></el-icon>返回
      </el-button>
      <div style="flex: 1" />
      <el-button @click="router.back()">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submit">保存</el-button>
    </div>

    <div class="card">
      <div class="section-label">基本信息</div>
      <el-form :model="form" label-width="110px">
        <div class="row">
          <el-form-item label="标准物质编号">
            <el-input v-model="form.code" placeholder="如 GBW(E) 130103" />
          </el-form-item>
          <el-form-item label="中文名称" required>
            <el-input v-model="form.name" placeholder="必填" />
          </el-form-item>
        </div>
        <div class="row">
          <el-form-item label="英文名称">
            <el-input v-model="form.name_en" />
          </el-form-item>
          <el-form-item label="CAS 号">
            <el-input v-model="form.cas_no" />
          </el-form-item>
        </div>
        <div class="row">
          <el-form-item label="类别">
            <el-input v-model="form.category" placeholder="如 国家二级" />
          </el-form-item>
          <el-form-item label="研制单位">
            <el-input v-model="form.producer" />
          </el-form-item>
        </div>
        <div class="row">
          <el-form-item label="联系电话">
            <el-input v-model="form.producer_phone" />
          </el-form-item>
          <el-form-item label="包装规格">
            <el-input v-model="form.pack_spec" placeholder="如 1mL/瓶" />
          </el-form-item>
        </div>
      </el-form>

      <div class="section-label">定值信息</div>
      <el-form :model="form" label-width="110px">
        <div class="row">
          <el-form-item label="标准值">
            <el-input v-model="form.standard_value" placeholder="支持高精度，如 1.00e-7；多组分可留空" />
          </el-form-item>
          <el-form-item label="定值单位">
            <el-input v-model="form.value_unit" placeholder="如 ng/µL" />
          </el-form-item>
        </div>
        <div class="row">
          <el-form-item label="相对不确定度">
            <el-input v-model="form.rel_uncertainty" placeholder="数值，如 2" />
          </el-form-item>
          <el-form-item label="不确定度说明">
            <el-input v-model="form.uncertainty_note" placeholder="如 k=2" />
          </el-form-item>
        </div>
        <div class="row">
          <el-form-item label="最小取样量">
            <el-input v-model="form.min_sample_amount" placeholder="未配置时留空，不要填 0" />
          </el-form-item>
          <el-form-item label="开瓶有效期">
            <el-input-number v-model="form.opened_shelf_life_days" :min="1" :max="3650" placeholder="天" style="width: 100%" />
          </el-form-item>
        </div>
      </el-form>

      <div class="section-label">储存与使用</div>
      <el-form :model="form" label-width="110px">
        <el-form-item label="储存条件">
          <el-input v-model="form.storage_condition" placeholder="如 冷藏、避光" />
        </el-form-item>
        <el-form-item label="使用说明">
          <el-input v-model="form.usage_note" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="计量溯源性">
          <el-input v-model="form.traceability_info" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="危险性说明">
          <el-input v-model="form.hazard_note" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>

      <div class="section-label">库存与采购</div>
      <el-form :model="form" label-width="110px">
        <div class="row">
          <el-form-item label="库存下限">
            <el-input v-model="form.min_stock_quantity" placeholder="留空=不设下限" />
          </el-form-item>
          <el-form-item label="下限单位">
            <el-select v-model="form.min_stock_unit" style="width: 100%">
              <el-option v-for="u in UNITS" :key="u" :label="u" :value="u" />
            </el-select>
          </el-form-item>
        </div>
        <div class="row">
          <el-form-item label="采购单位">
            <el-select v-model="form.purchase_unit" style="width: 100%">
              <el-option v-for="u in UNITS" :key="u" :label="u" :value="u" />
            </el-select>
          </el-form-item>
          <el-form-item label="每包装数量">
            <el-input v-model="form.purchase_pack_size" />
          </el-form-item>
        </div>
      </el-form>

      <div class="section-label">核验与来源</div>
      <el-form :model="form" label-width="110px">
        <div class="row">
          <el-form-item label="核验状态">
            <el-select v-model="form.verification_status" style="width: 100%">
              <el-option label="待核验" value="pending" />
              <el-option label="证书证据" value="certificate_verified" />
              <el-option label="已人工确认" value="verified" />
            </el-select>
          </el-form-item>
          <el-form-item label="数据来源">
            <el-select v-model="form.data_source" style="width: 100%">
              <el-option label="人工录入" value="manual" />
              <el-option label="证书" value="certificate" />
              <el-option label="导入" value="import" />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>

      <div class="notice warn" style="margin-top: 14px">
        <el-icon><WarningFilled /></el-icon>
        <span>
          档案保存后不会自动生成库存。新增批次时系统会自动建一张「待盘点」库存卡——
          证书只能证明标准物质及其参数，证明不了实际买了几瓶，需要盘点确认数量后才能领用。
        </span>
      </div>
    </div>
  </div>
</template>
