<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { qty, text, datetime, date } from '../utils/format'
import { CHANGE_TYPE_NAME, CHANGE_TYPE_TAG, VERIFY_NAME, VERIFY_TAG, STATUS_NAME, STATUS_TAG } from '../utils/dict'

const route = useRoute()
const loading = ref(false)
const materials = ref([])
const selected = ref(null)
const trace = ref(null)

const keyword = ref('')

async function load() {
  loading.value = true
  try {
    materials.value = await api.materials({})
    const preset = route.query.material_id || route.query.batch_id
    if (preset && materials.value.length) {
      let mid = Number(preset)
      if (route.query.batch_id) {
        const bs = await api.batches({ material_id: 0 })
        const b = bs.find((x) => x.id === Number(route.query.batch_id))
        if (b) mid = b.material_id
      }
      const m = materials.value.find((x) => x.id === mid)
      if (m) select(m)
    }
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

async function select(m) {
  selected.value = m
  loading.value = true
  try {
    trace.value = await api.materialTrace(m.id)
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const visible = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  if (!k) return materials.value
  return materials.value.filter((m) => [m.code, m.name, m.cas_no].some((x) => (x || '').toLowerCase().includes(k)))
})

onMounted(load)
</script>

<template>
  <div>
    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        全生命周期追溯：选一个物质，展示其档案 → 各批次 → 证书 → 库存流水 → 容器 → 使用项目
        → 审计记录的完整链路。用于答辩演示「物质/批次/人员/项目追溯」场景（场景 10）。
      </div>
    </div>

    <div class="row">
      <!-- 左：物质选择 -->
      <div class="card" style="max-width: 320px; flex-shrink: 0">
        <div class="card-title">选择物质</div>
        <el-input v-model="keyword" placeholder="搜索物质" clearable size="small" style="margin-bottom: 10px">
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <div style="max-height: 520px; overflow-y: auto">
          <div
            v-for="m in visible"
            :key="m.id"
            class="trace-item"
            :class="{ active: selected?.id === m.id }"
            @click="select(m)"
          >
            <div style="font-weight: 500">{{ m.name }}</div>
            <div class="cell-sub mono">{{ m.code }}</div>
          </div>
          <div v-if="!visible.length" class="empty">无匹配物质</div>
        </div>
      </div>

      <!-- 右：追溯链路 -->
      <div v-if="trace" v-loading="loading">
        <el-card shadow="never">
          <template #header>
            <span style="font-weight: 600">物质档案</span>
            <el-tag v-if="trace.material" :type="STATUS_TAG[trace.material.status]" size="small" style="margin-left: 8px">
              {{ STATUS_NAME[trace.material.status] }}
            </el-tag>
          </template>
          <div class="field-grid" v-if="trace.material">
            <div class="field"><div class="field-label">编号</div><div class="field-value mono">{{ trace.material.code }}</div></div>
            <div class="field"><div class="field-label">名称</div><div class="field-value">{{ trace.material.name }}</div></div>
            <div class="field"><div class="field-label">核验状态</div><div class="field-value">
              <el-tag :type="VERIFY_TAG[trace.material.verification_status] || 'info'" size="small">
                {{ VERIFY_NAME[trace.material.verification_status] || trace.material.verification_status }}
              </el-tag>
            </div></div>
            <div class="field"><div class="field-label">生产单位</div><div class="field-value">{{ text(trace.material.producer) }}</div></div>
          </div>
        </el-card>

        <el-card shadow="never" style="margin-top: 16px">
          <template #header>
            <span style="font-weight: 600">批次（{{ trace.batches?.length || 0 }}）</span>
            <span class="cell-sub" style="margin-left: 8px">按入库时间排序</span>
          </template>
          <el-table :data="trace.batches" size="small" stripe>
            <el-table-column label="批号" width="120">
              <template #default="{ row }"><span class="mono">{{ row.batch_no }}</span></template>
            </el-table-column>
            <el-table-column label="证书日期" width="105">
              <template #default="{ row }">{{ date(row.certification_date) }}</template>
            </el-table-column>
            <el-table-column label="有效期至" width="105">
              <template #default="{ row }">
                <span :class="row.expiry_date && row.expiry_date < new Date().toISOString().slice(0, 10) ? 'text-danger' : ''">
                  {{ date(row.expiry_date) }}
                </span>
              </template>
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
            <el-table-column label="备注" prop="remark" min-width="160" show-overflow-tooltip />
          </el-table>
        </el-card>

        <div class="row" style="margin-top: 16px">
          <el-card shadow="never">
            <template #header><span style="font-weight: 600">证书（{{ trace.certificates?.length || 0 }}）</span></template>
            <el-table :data="trace.certificates" size="small" stripe>
              <el-table-column label="证书编号" min-width="170">
                <template #default="{ row }"><span class="mono">{{ text(row.cert_no) }}</span></template>
              </el-table-column>
              <el-table-column label="版本" width="60">
                <template #default="{ row }">{{ row.cert_version || '—' }}</template>
              </el-table-column>
              <el-table-column label="签发日期" width="100">
                <template #default="{ row }">{{ date(row.issued_date) }}</template>
              </el-table-column>
              <el-table-column label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="row.is_current ? 'success' : 'info'" size="small">{{ row.is_current ? '现行' : '历史' }}</el-tag>
                </template>
              </el-table-column>
              <template #empty><div class="empty">无证书</div></template>
            </el-table>
          </el-card>

          <el-card shadow="never">
            <template #header><span style="font-weight: 600">使用项目（{{ trace.projects?.length || 0 }}）</span></template>
            <el-table :data="trace.projects" size="small" stripe>
              <el-table-column label="项目" min-width="150" prop="name" />
              <el-table-column label="编号" width="120">
                <template #default="{ row }"><span class="mono">{{ row.code || '—' }}</span></template>
              </el-table-column>
              <el-table-column label="类别" prop="category" width="80" />
              <template #empty><div class="empty">未被项目引用</div></template>
            </el-table>
          </el-card>
        </div>

        <el-card shadow="never" style="margin-top: 16px">
          <template #header>
            <span style="font-weight: 600">库存流水（{{ trace.stock_logs?.length || 0 }} 条）</span>
            <span class="cell-sub" style="margin-left: 8px">该物质全部批次的出入记录</span>
          </template>
          <el-table :data="trace.stock_logs" size="small" stripe>
            <el-table-column label="时间" width="160">
              <template #default="{ row }">{{ datetime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="类型" width="100">
              <template #default="{ row }">
                <el-tag :type="CHANGE_TYPE_TAG[row.change_type]" size="small">{{ CHANGE_TYPE_NAME[row.change_type] }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="批号" width="100">
              <template #default="{ row }"><span class="mono">{{ row.batch_no }}</span></template>
            </el-table-column>
            <el-table-column label="数量" width="100">
              <template #default="{ row }">
                <span :class="row.change_type === 2 ? 'text-danger' : row.change_type === 1 ? 'text-ok' : ''">
                  {{ row.change_type === 2 ? '-' : row.change_type === 1 ? '+' : '' }}{{ qty(row.quantity) }} {{ row.quantity_unit }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="前 → 后" width="100">
              <template #default="{ row }"><span class="mono muted">{{ qty(row.before_quantity) }} → {{ qty(row.after_quantity) }}</span></template>
            </el-table-column>
            <el-table-column label="经手人" width="90">
              <template #default="{ row }">{{ text(row.handled_by, row.operator) }}</template>
            </el-table-column>
            <el-table-column label="用途/原因" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">{{ row.purpose || row.reason || '—' }}</template>
            </el-table-column>
            <template #empty><div class="empty">无流水</div></template>
          </el-table>
        </el-card>

        <el-card shadow="never" style="margin-top: 16px">
          <template #header><span style="font-weight: 600">审计记录（{{ trace.audit?.length || 0 }} 条）</span></template>
          <el-table :data="trace.audit" size="small" stripe>
            <el-table-column label="时间" width="160">
              <template #default="{ row }">{{ datetime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" prop="action" width="150">
              <template #default="{ row }"><span class="mono">{{ row.action }}</span></template>
            </el-table-column>
            <el-table-column label="操作人" prop="username_snapshot" width="100" />
            <el-table-column label="变更前" min-width="150" show-overflow-tooltip>
              <template #default="{ row }"><span class="mono muted" style="font-size: 12px">{{ row.before_data || '—' }}</span></template>
            </el-table-column>
            <el-table-column label="变更后" min-width="150" show-overflow-tooltip>
              <template #default="{ row }"><span class="mono" style="font-size: 12px">{{ row.after_data || '—' }}</span></template>
            </el-table-column>
            <template #empty><div class="empty">无审计记录</div></template>
          </el-table>
        </el-card>

        <el-card v-if="trace.containers?.length" shadow="never" style="margin-top: 16px">
          <template #header><span style="font-weight: 600">容器（{{ trace.containers.length }}）</span></template>
          <el-table :data="trace.containers" size="small" stripe>
            <el-table-column label="容器" width="120">
              <template #default="{ row }"><span class="mono">{{ row.container_code }}</span></template>
            </el-table-column>
            <el-table-column label="余量" width="100">
              <template #default="{ row }">{{ qty(row.remaining_quantity) }} {{ row.quantity_unit }}</template>
            </el-table-column>
            <el-table-column label="实际截止" width="105">
              <template #default="{ row }">{{ date(row.effective_expiry_date) }}</template>
            </el-table-column>
            <el-table-column label="状态" prop="status_name" width="90" />
          </el-table>
        </el-card>
      </div>

      <el-card v-else shadow="never" style="min-height: 400px">
        <el-empty description="从左侧选择一个物质开始追溯" />
      </el-card>
    </div>
  </div>
</template>

<style scoped>
.trace-item {
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  margin-bottom: 4px;
  border: 1px solid transparent;
}
.trace-item:hover { background: #f4f6fa; }
.trace-item.active { background: var(--brand-soft); border-color: var(--brand); }
</style>
