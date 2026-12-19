<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { date } from '../utils/format'
import { QUALITY_LEVEL_NAME, QUALITY_LEVEL_TAG } from '../utils/dict'
import { isAdmin } from '../utils/perm'

const loading = ref(false)
const summary = ref(null)
const issues = ref([])
const levelFilter = ref('')

async function load() {
  loading.value = true
  try {
    const [s, i] = await Promise.all([api.dataQualitySummary(), api.dataQualityIssues({ page_size: 100 })])
    summary.value = s
    issues.value = i.items || []
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const visible = computed(() => {
  if (!levelFilter.value) return issues.value
  return issues.value.filter((i) => i.level === levelFilter.value)
})

/** target 形如 batch:31，前端跳转 */
function goto(issue) {
  const [type, id] = String(issue.target || '').split(':')
  const map = {
    material: `#/materials/${id}`,
    batch: `#/batches`,
    stock: `#/stock`,
    device: `#/devices`,
    batch: `#/batches`
  }
  const url = map[type]
  if (url) {
    window.location.hash = url
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        数据质量体检：P0 严重（影响可用性判断）→ P1 风险 → P2 需完善 → INFO 提示。
        目标是让「档案可信」——缺有效期、待核验、待盘点的数据都会被点名。
      </div>
    </div>

    <div v-if="summary" class="stat-grid" style="margin-bottom: 16px">
      <div class="stat danger">
        <div class="stat-label">P0 严重</div>
        <div class="stat-value">{{ summary.P0 }}</div>
        <div class="stat-hint">影响可用性判断</div>
      </div>
      <div class="stat warn">
        <div class="stat-label">P1 风险</div>
        <div class="stat-value">{{ summary.P1 }}</div>
        <div class="stat-hint">需尽快处理</div>
      </div>
      <div class="stat">
        <div class="stat-label">P2 需完善</div>
        <div class="stat-value">{{ summary.P2 }}</div>
        <div class="stat-hint">建议补录</div>
      </div>
      <div class="stat">
        <div class="stat-label">INFO 提示</div>
        <div class="stat-value">{{ summary.INFO }}</div>
        <div class="stat-hint">知悉即可</div>
      </div>
      <div class="stat ok">
        <div class="stat-label">体检时间</div>
        <div class="stat-value" style="font-size: 16px; margin-top: 10px">{{ date(summary.as_of) }}</div>
        <div class="stat-hint">共 {{ summary.total }} 项</div>
      </div>
    </div>

    <el-card shadow="never">
      <template #header>
        <div style="display: flex; align-items: center; justify-content: space-between">
          <span style="font-weight: 600">问题清单</span>
          <el-select v-model="levelFilter" style="width: 130px" clearable placeholder="全部级别">
            <el-option label="P0 严重" value="P0" />
            <el-option label="P1 风险" value="P1" />
            <el-option label="P2 需完善" value="P2" />
            <el-option label="INFO" value="INFO" />
          </el-select>
        </div>
      </template>
      <el-table :data="visible" v-loading="loading" stripe>
        <el-table-column label="级别" width="100">
          <template #default="{ row }">
            <el-tag :type="QUALITY_LEVEL_TAG[row.level]" size="small">{{ QUALITY_LEVEL_NAME[row.level] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="检查项" width="240">
          <template #default="{ row }"><span class="mono">{{ row.check }}</span></template>
        </el-table-column>
        <el-table-column label="问题描述" min-width="320">
          <template #default="{ row }">{{ row.message }}</template>
        </el-table-column>
        <el-table-column label="对象" width="120">
          <template #default="{ row }">
            <el-button v-if="row.target" link type="primary" size="small" @click="goto(row)">
              <span class="mono">{{ row.target }}</span>
            </el-button>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">当前筛选下没有问题</div>
        </template>
      </el-table>
    </el-card>
  </div>
</template>
