<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { text, date, datetime } from '../utils/format'
import { CERT_VERIFY_NAME, CERT_VERIFY_TAG, DATA_SOURCE_NAME } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const router = useRouter()
const loading = ref(false)
const list = ref([])
const keyword = ref('')
const statusFilter = ref('')

async function load() {
  loading.value = true
  try {
    list.value = await api.certificates({ keyword: keyword.value, verification_status: statusFilter.value })
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const visible = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  if (!k) return list.value
  return list.value.filter((c) =>
    [c.material_code, c.material_name, c.cert_no, c.original_filename, c.batch_no]
      .some((x) => (x || '').toLowerCase().includes(k))
  )
})

function reset() {
  keyword.value = ''
  statusFilter.value = ''
  load()
}

// 上传证书
const uploadRef = ref(null)
const uploading = ref(false)

function pickFile() {
  if (!can('certUpload')) {
    ElMessage.warning(denyText('certUpload'))
    return
  }
  uploadRef.value?.click()
}

async function onFile(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file) return
  if (!/\.pdf$/i.test(file.name)) {
    ElMessage.warning('请上传 PDF 证书')
    return
  }
  uploading.value = true
  try {
    const res = await api.uploadCertificate(file)
    ElMessage.success(`证书已上传（#${res.certificate_id ?? res.id}），进入待识别状态`)
    load()
    // 跳到详情页继续识别流程
    router.push(`/certificates/${res.certificate_id ?? res.id}`)
  } catch {
    /* 拦截器已提示 */
  } finally {
    uploading.value = false
  }
}

function sizeText(n) {
  if (!n) return '—'
  if (n > 1048576) return (n / 1048576).toFixed(1) + ' MB'
  return Math.round(n / 1024) + ' KB'
}

onMounted(load)
</script>

<template>
  <div>
    <input ref="uploadRef" type="file" accept=".pdf" style="display: none" @change="onFile" />
    <div class="toolbar">
      <el-input v-model="keyword" placeholder="按物质 / 证书编号 / 文件名搜索" clearable style="width: 300px" @keyup.enter="load" @clear="load">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-select v-model="statusFilter" style="width: 170px" @change="load" placeholder="核验状态">
        <el-option label="全部状态" value="" />
        <el-option v-for="(v, k) in CERT_VERIFY_NAME" :key="k" :label="v" :value="k" />
      </el-select>
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="reset">重置</el-button>
      <div style="flex: 1" />
      <el-tooltip :disabled="can('certUpload')" :content="denyText('certUpload')">
        <span>
          <el-button type="primary" :loading="uploading" :disabled="!can('certUpload')" @click="pickFile">
            <el-icon style="margin-right: 4px"><Upload /></el-icon>上传证书
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        证书是档案的原始凭证：上传 PDF → Agent/AI 识别提取 → 管理员确认 → 自动建档（物质 + 批次）。
        文件按 SHA-256 去重，重复上传不会覆盖现行版本。识别草稿必须含有效期才允许建档。
      </div>
    </div>

    <el-card shadow="never">
      <el-table :data="visible" v-loading="loading" stripe>
        <el-table-column label="证书编号" min-width="200">
          <template #default="{ row }">
            <span class="mono">{{ text(row.cert_no) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="标准物质" min-width="210" show-overflow-tooltip>
          <template #default="{ row }">
            <div>{{ row.material_name || '—' }}</div>
            <div class="cell-sub mono">{{ row.material_code || '' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="批号" width="100">
          <template #default="{ row }"><span class="mono">{{ text(row.batch_no) }}</span></template>
        </el-table-column>
        <el-table-column label="版本" width="60">
          <template #default="{ row }">{{ row.cert_version || '—' }}</template>
        </el-table-column>
        <el-table-column label="签发日期" width="100">
          <template #default="{ row }">{{ date(row.issued_date) }}</template>
        </el-table-column>
        <el-table-column label="核验状态" width="120">
          <template #default="{ row }">
            <el-tag :type="CERT_VERIFY_TAG[row.verification_status] || 'info'" size="small">
              {{ CERT_VERIFY_NAME[row.verification_status] || row.verification_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="现行" width="70">
          <template #default="{ row }">
            <el-tag :type="row.is_current ? 'success' : 'info'" size="small">{{ row.is_current ? '现行' : '历史' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="文件" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="mono" style="font-size: 12px">{{ row.original_filename || row.file_path }}</div>
            <div class="cell-sub">{{ sizeText(row.file_size) }} · SHA-256 已存档</div>
          </template>
        </el-table-column>
        <el-table-column label="上传时间" width="160">
          <template #default="{ row }">{{ datetime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="router.push(`/certificates/${row.id}`)">详情</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">暂无证书</div>
        </template>
      </el-table>
    </el-card>
  </div>
</template>
