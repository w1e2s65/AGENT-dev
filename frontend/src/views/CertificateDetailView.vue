<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, isMock } from '../api'
import { text, date, datetime } from '../utils/format'
import { CERT_VERIFY_NAME, CERT_VERIFY_TAG, UNCERTAINTY_TYPE_NAME, EXTRACTION_NAME } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const cert = ref(null)
const history = ref(null)
const integrity = ref(null)
const submitting = ref(false)

async function load() {
  loading.value = true
  try {
    const id = route.params.id
    const [c, h, i] = await Promise.all([
      api.certificate(id),
      api.certificateHistory(id).catch(() => null),
      api.certificateIntegrity(id).catch(() => null)
    ])
    cert.value = c
    history.value = h
    integrity.value = i
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const isPending = computed(() => cert.value?.verification_status === 'pending')
const isPendingExtraction = computed(() => cert.value?.verification_status === 'pending_extraction')

/** Agent 识别草稿（演示：从 history.extractions 读） */
const draft = ref(null)
const draftForm = ref({})

async function loadDraft() {
  const ext = history.value?.extractions?.[0]
  if (ext?.payload) {
    draft.value = ext
    const p = ext.payload
    draftForm.value = {
      material_code: p.material?.code || cert.value?.material_code || '',
      material_name: p.material?.name || cert.value?.material_name || '',
      batch_no: p.batch?.batch_no || cert.value?.batch_no || '',
      expiry_date: p.batch?.expiry_date || '',
      cert_no: p.cert?.cert_no || cert.value?.cert_no || '',
      issued_by: p.cert?.issued_by || cert.value?.issued_by || '',
      issued_date: p.cert?.issued_date || cert.value?.issued_date || '',
      values: (p.values || []).map((v) => ({ ...v }))
    }
  }
}

function addValue() {
  draftForm.value.values.push({ component: '', standard_value: '', value_unit: 'ng/µL', uncertainty: '', uncertainty_type: 'relative', uncertainty_unit: '%', coverage_factor: 'k=2' })
}

function removeValue(i) {
  draftForm.value.values.splice(i, 1)
}

/** 提交识别结果 → 后端校验必须有有效期和至少一条定值 */
async function submitExtraction() {
  const f = draftForm.value
  if (!f.material_name) return ElMessage.warning('请填写物质名称')
  if (!f.batch_no) return ElMessage.warning('请填写批号')
  if (!f.expiry_date) return ElMessage.warning('有效期必填：正式档案必须有有效期')
  if (!f.values.length) return ElMessage.warning('至少填写一条定值')
  submitting.value = true
  try {
    await api.submitExtraction(route.params.id, {
      material: { code: f.material_code || null, name: f.material_name },
      batch: { batch_no: f.batch_no, certification_date: f.issued_date || null, expiry_date: f.expiry_date },
      cert: { cert_no: f.cert_no || null, issued_by: f.issued_by || null, issued_date: f.issued_date || null },
      values: f.values.filter((v) => v.standard_value).map((v) => ({
        component: v.component || null,
        standard_value: v.standard_value,
        value_unit: v.value_unit,
        uncertainty: v.uncertainty || null,
        uncertainty_type: v.uncertainty_type,
        uncertainty_unit: v.uncertainty_unit || '%',
        coverage_factor: v.coverage_factor || null
      }))
    })
    ElMessage.success('识别草稿已保存，等待管理员确认')
    load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    submitting.value = false
  }
}

async function confirm() {
  try {
    await ElMessageBox.confirm(
      '确认后自动建档：新建/匹配物质 + 新建批次，库存卡为「待盘点」状态（证书不能证明实际库存）。确认继续？',
      '确认识别结果',
      { type: 'warning' }
    )
    const res = await api.confirmCertificate(route.params.id)
    ElMessage.success(res?.message || '已建档')
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

async function reject() {
  try {
    const { value } = await ElMessageBox.prompt('请填写驳回原因（会记入审计日志）', '驳回识别', {
      inputValidator: (v) => (v && v.trim() ? true : '原因必填')
    })
    await api.rejectCertificate(route.params.id, value.trim())
    ElMessage.success('已驳回')
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

const statusStep = computed(() => {
  const s = cert.value?.verification_status
  if (s === 'rejected') return 3
  if (s === 'verified') return 3
  if (s === 'pending') return 2
  return 1
})

onMounted(async () => {
  await load()
  await loadDraft()
})
</script>

<template>
  <div v-loading="loading">
    <div v-if="cert">
      <div class="toolbar">
        <el-button @click="router.back()">
          <el-icon><ArrowLeft /></el-icon>返回
        </el-button>
        <div style="flex: 1" />
        <el-tag :type="CERT_VERIFY_TAG[cert.verification_status] || 'info'" size="large">
          {{ CERT_VERIFY_NAME[cert.verification_status] || cert.verification_status }}
        </el-tag>
      </div>

      <!-- 流程步骤 -->
      <el-card shadow="never">
        <el-steps :active="statusStep" align-center style="max-width: 720px; margin: 0 auto">
          <el-step title="上传 PDF" description="SHA-256 去重存档" />
          <el-step title="AI 识别提取" description="Agent 生成结构化草稿" />
          <el-step title="人工确认建档" description="管理员核对后入库" />
        </el-steps>
      </el-card>

      <!-- 基本信息 -->
      <el-card shadow="never" style="margin-top: 16px">
        <template #header><span style="font-weight: 600">证书信息</span></template>
        <div class="field-grid">
          <div class="field"><div class="field-label">证书编号</div><div class="field-value mono">{{ text(cert.cert_no) }}</div></div>
          <div class="field"><div class="field-label">标准物质</div><div class="field-value">{{ cert.material_name || '待识别' }}</div></div>
          <div class="field"><div class="field-label">物质编号</div><div class="field-value mono">{{ text(cert.material_code) }}</div></div>
          <div class="field"><div class="field-label">批号</div><div class="field-value mono">{{ text(cert.batch_no) }}</div></div>
          <div class="field"><div class="field-label">版本</div><div class="field-value">{{ cert.cert_version || '—' }}</div></div>
          <div class="field"><div class="field-label">签发单位</div><div class="field-value">{{ text(cert.issued_by) }}</div></div>
          <div class="field"><div class="field-label">签发日期</div><div class="field-value">{{ date(cert.issued_date) }}</div></div>
          <div class="field"><div class="field-label">上传时间</div><div class="field-value">{{ datetime(cert.created_at) }}</div></div>
          <div class="field"><div class="field-label">原始文件</div><div class="field-value mono" style="font-size: 12px">{{ cert.original_filename }}</div></div>
        </div>
        <div v-if="integrity" class="notice ok" style="margin: 14px 0 0">
          <el-icon><Lock /></el-icon>
          <div>
            文件完整性校验通过：PDF 魔数正常，SHA-256
            <span class="mono">{{ String(integrity.file_sha256 || '').slice(0, 16) }}…</span>
            与存档一致（{{ (integrity.file_size / 1024).toFixed(0) }} KB）
          </div>
        </div>
      </el-card>

      <!-- 待确认草稿 -->
      <el-card v-if="isPending" shadow="never" style="margin-top: 16px">
        <template #header>
          <span style="font-weight: 600">Agent 识别草稿 — 待管理员确认</span>
          <span class="cell-sub" style="margin-left: 8px">确认前可修改任何字段</span>
        </template>

        <el-alert type="warning" :closable="false" style="margin-bottom: 14px"
          title="证书不能证明实际库存，建档后库存卡为「待盘点」状态" />

        <div v-if="draftForm.material_name !== undefined" class="field-grid" style="margin-bottom: 14px">
          <div class="field"><div class="field-label">物质名称</div><div class="field-value"><el-input v-model="draftForm.material_name" /></div></div>
          <div class="field"><div class="field-label">物质编号</div><div class="field-value"><el-input v-model="draftForm.material_code" placeholder="可空" /></div></div>
          <div class="field"><div class="field-label">批号</div><div class="field-value"><el-input v-model="draftForm.batch_no" /></div></div>
          <div class="field"><div class="field-label">有效期至</div><div class="field-value">
            <el-date-picker v-model="draftForm.expiry_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </div></div>
          <div class="field"><div class="field-label">证书编号</div><div class="field-value"><el-input v-model="draftForm.cert_no" /></div></div>
          <div class="field"><div class="field-label">签发单位</div><div class="field-value"><el-input v-model="draftForm.issued_by" /></div></div>
        </div>

        <div class="section-label">定值信息（{{ draftForm.values?.length || 0 }} 条）</div>
        <el-table :data="draftForm.values" size="small" border>
          <el-table-column label="组分" width="110">
            <template #default="{ row }"><el-input v-model="row.component" placeholder="单组分可空" size="small" /></template>
          </el-table-column>
          <el-table-column label="标准值" width="110">
            <template #default="{ row }"><el-input v-model="row.standard_value" size="small" /></template>
          </el-table-column>
          <el-table-column label="单位" width="110">
            <template #default="{ row }"><el-input v-model="row.value_unit" size="small" /></template>
          </el-table-column>
          <el-table-column label="不确定度" width="100">
            <template #default="{ row }"><el-input v-model="row.uncertainty" size="small" /></template>
          </el-table-column>
          <el-table-column label="类型" width="110">
            <template #default="{ row }">
              <el-select v-model="row.uncertainty_type" size="small">
                <el-option label="相对" value="relative" />
                <el-option label="扩展" value="expanded" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="包含因子" width="90">
            <template #default="{ row }"><el-input v-model="row.coverage_factor" size="small" /></template>
          </el-table-column>
          <el-table-column label="操作" width="70">
            <template #default="{ $index }">
              <el-button link type="danger" size="small" @click="removeValue($index)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-button size="small" style="margin-top: 8px" @click="addValue">+ 添加定值</el-button>

        <div style="margin-top: 18px; display: flex; gap: 10px">
          <el-button type="primary" :disabled="!can('certConfirm')" :title="can('certConfirm') ? '' : denyText('certConfirm')" @click="confirm">
            ✓ 确认无误，建档
          </el-button>
          <el-button type="danger" plain :disabled="!can('certConfirm')" @click="reject">驳回识别</el-button>
        </div>
      </el-card>

      <!-- 待识别提示 -->
      <el-card v-else-if="isPendingExtraction" shadow="never" style="margin-top: 16px">
        <template #header><span style="font-weight: 600">识别流程</span></template>
        <div class="notice warn">
          <el-icon><Loading /></el-icon>
          <div>
            <div style="font-weight: 600">等待 Agent 识别</div>
            <div style="font-size: 12px; margin-top: 4px">
              Agent 组的证书识别服务会轮询待识别证书（pending_extraction），提取物质名称、批号、有效期与定值，
              并通过 <span class="mono">submit_extraction</span> 提交草稿。提交后这里会显示草稿供管理员确认。
              <template v-if="isMock()"> 当前为脱机演示模式，可到「智能助手」页面模拟识别。</template>
            </div>
          </div>
        </div>
      </el-card>

      <!-- 历史与审计 -->
      <el-card v-if="history?.audit?.length" shadow="never" style="margin-top: 16px">
        <template #header><span style="font-weight: 600">操作历史（{{ history.audit.length }}）</span></template>
        <el-table :data="history.audit" size="small" stripe>
          <el-table-column label="时间" width="165">
            <template #default="{ row }">{{ datetime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="180">
            <template #default="{ row }"><span class="mono">{{ row.action }}</span></template>
          </el-table-column>
          <el-table-column label="操作人" prop="username_snapshot" width="100" />
          <el-table-column label="原因" min-width="150" show-overflow-tooltip>
            <template #default="{ row }">{{ text(row.reason) }}</template>
          </el-table-column>
          <el-table-column label="变更后" min-width="180" show-overflow-tooltip>
            <template #default="{ row }"><span class="mono muted" style="font-size: 12px">{{ row.after_data || '—' }}</span></template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>

    <el-empty v-else-if="!loading" description="证书不存在或已删除" />
  </div>
</template>
