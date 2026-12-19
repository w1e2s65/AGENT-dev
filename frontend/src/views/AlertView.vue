<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { text, datetime, date } from '../utils/format'
import { ALERT_TYPE_NAME, SEVERITY_NAME, SEVERITY_TAG } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const overview = ref(null)
const events = ref([])
const statusFilter = ref('open')
const typeFilter = ref('')
const running = ref(false)

async function load() {
  loading.value = true
  try {
    const [ov, ev] = await Promise.all([api.alertsOverview(), api.alertEvents({ status: statusFilter.value })])
    overview.value = ov
    events.value = ev
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const visible = computed(() => {
  if (!typeFilter.value) return events.value
  return events.value.filter((a) => a.alert_type === typeFilter.value)
})

function reset() {
  statusFilter.value = 'open'
  typeFilter.value = ''
  load()
}

async function ack(a) {
  try {
    await api.ackAlert(a.id)
    ElMessage.success('已确认（保留告警，标记已知悉）')
    load()
  } catch {
    /* 拦截器已提示 */
  }
}

async function resolve(a) {
  try {
    await ElMessageBox.confirm(`确认处理完成「${a.title}」？处理后不再显示。`, '处理预警', { type: 'warning' })
    await api.resolveAlert(a.id)
    ElMessage.success('已处理')
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

async function runNow() {
  running.value = true
  try {
    await api.runAlerts()
    ElMessage.success('预警扫描已执行')
    load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    running.value = false
  }
}

const typeCount = (t) => overview.value?.summary?.by_type?.[t] ?? 0

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <el-select v-model="statusFilter" style="width: 130px" @change="load">
        <el-option label="未处理" value="open" />
        <el-option label="已处理" value="resolved" />
        <el-option label="全部" value="" />
      </el-select>
      <el-select v-model="typeFilter" style="width: 190px" clearable placeholder="按类型筛选">
        <el-option v-for="(v, k) in ALERT_TYPE_NAME" :key="k" :label="`${v} (${typeCount(k)})`" :value="k" />
      </el-select>
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="reset">重置</el-button>
      <div style="flex: 1" />
      <el-tooltip :disabled="can('alertRun')" :content="denyText('alertRun')">
        <span>
          <el-button :disabled="!can('alertRun')" :loading="running" @click="runNow">
            <el-icon style="margin-right: 4px"><Refresh /></el-icon>立即扫描
          </el-button>
        </span>
      </el-tooltip>
    </div>

    <!-- 总览 -->
    <div v-if="overview" class="stat-grid" style="margin-bottom: 16px">
      <div class="stat" :class="overview.summary.by_severity.critical ? 'danger' : ''">
        <div class="stat-label">未处理预警</div>
        <div class="stat-value">{{ overview.summary.open_count }}</div>
        <div class="stat-hint">critical {{ overview.summary.by_severity.critical || 0 }} · warning {{ overview.summary.by_severity.warning || 0 }} · info {{ overview.summary.by_severity.info || 0 }}</div>
      </div>
      <div class="stat warn">
        <div class="stat-label">批次过期</div>
        <div class="stat-value">{{ typeCount('expired') }}</div>
        <div class="stat-hint">已过期批次不可领用</div>
      </div>
      <div class="stat warn">
        <div class="stat-label">临期预警</div>
        <div class="stat-value">{{ typeCount('expiring_7') + typeCount('expiring_30') + typeCount('expiring_60') + typeCount('expiring_90') }}</div>
        <div class="stat-hint">7/30/60/90 天四档</div>
      </div>
      <div class="stat" :class="typeCount('low_stock_batch') ? 'warn' : ''">
        <div class="stat-label">低库存</div>
        <div class="stat-value">{{ typeCount('low_stock_batch') }}</div>
        <div class="stat-hint">库存 ≤ 下限</div>
      </div>
      <div class="stat" :class="typeCount('device_calibration_expired') ? 'danger' : ''">
        <div class="stat-label">设备校准过期</div>
        <div class="stat-value">{{ typeCount('device_calibration_expired') }}</div>
        <div class="stat-hint">过期即任务阻断</div>
      </div>
    </div>

    <div v-if="overview?.suggestion" class="notice warn">
      <el-icon><Warning /></el-icon>
      <div>{{ overview.suggestion }}</div>
    </div>

    <el-card shadow="never">
      <template #header>
        <span style="font-weight: 600">预警事件</span>
        <span class="cell-sub" style="margin-left: 8px">确认 = 知悉但暂不处理；处理 = 关闭该预警</span>
      </template>
      <el-table :data="visible" v-loading="loading" stripe>
        <el-table-column label="级别" width="90">
          <template #default="{ row }">
            <el-tag :type="SEVERITY_TAG[row.severity]" size="small">{{ SEVERITY_NAME[row.severity] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="130">
          <template #default="{ row }">
            {{ ALERT_TYPE_NAME[row.alert_type] || row.alert_type }}
          </template>
        </el-table-column>
        <el-table-column label="内容" min-width="320" show-overflow-tooltip>
          <template #default="{ row }">
            <div style="font-weight: 500">{{ row.title }}</div>
            <div class="cell-sub">{{ row.message }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.status === 'open' ? 'danger' : 'success'" size="small">
              {{ row.status === 'open' ? '未处理' : '已处理' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="最近发现" width="165">
          <template #default="{ row }">{{ datetime(row.last_seen_at) }}</template>
        </el-table-column>
        <el-table-column label="确认/处理时间" width="165">
          <template #default="{ row }">
            <span v-if="row.resolved_at">{{ datetime(row.resolved_at) }}</span>
            <span v-else-if="row.acknowledged_at" class="muted">{{ datetime(row.acknowledged_at) }}（已确认）</span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'open'">
              <el-button link type="primary" size="small" :disabled="!can('alertAck')" @click="ack(row)">确认</el-button>
              <el-button link type="success" size="small" :disabled="!can('alertResolve')" @click="resolve(row)">处理完成</el-button>
            </template>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">当前筛选下没有预警</div>
        </template>
      </el-table>
    </el-card>
  </div>
</template>
