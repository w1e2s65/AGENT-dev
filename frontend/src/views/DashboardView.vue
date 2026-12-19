<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { daysText, qty, date, text } from '../utils/format'
import {
  ALERT_TYPE_NAME, SEVERITY_NAME, SEVERITY_TAG, VERIFY_NAME, VERIFY_TAG,
  CALIBRATION_NAME, CALIBRATION_TAG, CHANGE_TYPE_NAME, CHANGE_TYPE_TAG
} from '../utils/dict'

const router = useRouter()
const loading = ref(false)
const overview = ref({})
const alerts = ref({ summary: {}, top_critical: [], top_warnings: [], suggestion: '' })
const expiry = ref([])
const lowStock = ref([])
const deviceAlerts = ref([])
const recentLogs = ref([])

async function load() {
  loading.value = true
  try {
    const [ov, al, ex, ls, dv, logs] = await Promise.all([
      api.statsOverview(),
      api.alertsOverview(),
      api.expiryAlerts(90),
      api.stockAlerts(),
      api.deviceCertAlerts(),
      api.stockLogs({ limit: 8 })
    ])
    overview.value = ov
    alerts.value = al
    expiry.value = ex
    lowStock.value = ls
    deviceAlerts.value = dv
    recentLogs.value = logs
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

/** 到期预警取最近的 8 条 */
const expiryTop = computed(() => expiry.value.slice(0, 8))

const stats = computed(() => {
  const o = overview.value
  return [
    { label: '标准物质', value: o.materials ?? '—', hint: `批次 ${o.batches ?? '—'} 个`, kind: '' },
    { label: '有效库存', value: o.effective_stock_bottles ?? '—', hint: '已核验·未过期·已盘点', kind: 'ok' },
    { label: '已过期批次', value: o.expired_batches ?? '—', hint: '禁止领用', kind: o.expired_batches ? 'danger' : '' },
    { label: '待盘点', value: o.pending_count ?? '—', hint: '数量未知，不可当缺货', kind: o.pending_count ? 'warn' : '' },
    { label: '待核验物质', value: o.unverified_materials ?? '—', hint: '未核验不得领用', kind: o.unverified_materials ? 'warn' : '' },
    { label: '未处理预警', value: o.open_alerts ?? '—', hint: '点击查看', kind: o.open_alerts ? 'danger' : '' }
  ]
})

/** 预警按级别汇总 */
const severityBars = computed(() => {
  const s = alerts.value.summary?.by_severity || {}
  return [
    { key: 'critical', name: SEVERITY_NAME.critical, count: s.critical || 0, color: '#dc3a3a' },
    { key: 'warning', name: SEVERITY_NAME.warning, count: s.warning || 0, color: '#e08a00' },
    { key: 'info', name: SEVERITY_NAME.info, count: s.info || 0, color: '#1f6feb' }
  ]
})

const totalAlerts = computed(() => severityBars.value.reduce((a, b) => a + b.count, 0))

function barWidth(count) {
  if (!totalAlerts.value) return 0
  return Math.round((count / totalAlerts.value) * 100)
}

let timer = null
onMounted(() => {
  load()
  // 后端建议 60s 轮询
  timer = setInterval(load, 60000)
})
onUnmounted(() => timer && clearInterval(timer))
</script>

<template>
  <div v-loading="loading">
    <!-- 指标卡 -->
    <div class="stat-grid">
      <div
        v-for="s in stats"
        :key="s.label"
        class="stat"
        :class="s.kind"
        :style="s.label === '未处理预警' ? 'cursor:pointer' : ''"
        @click="s.label === '未处理预警' && router.push('/alerts')"
      >
        <div class="stat-label">{{ s.label }}</div>
        <div class="stat-value">{{ s.value }}</div>
        <div class="stat-hint">{{ s.hint }}</div>
      </div>
    </div>

    <!-- 预警级别分布 -->
    <div class="card" style="margin-top: 16px">
      <div class="card-title">
        预警概况
        <span class="sub">数据日期 {{ overview.as_of || '—' }}</span>
      </div>
      <div class="row">
        <div style="flex: 1.4">
          <div v-for="b in severityBars" :key="b.key" style="margin-bottom: 12px">
            <div style="display: flex; justify-content: space-between; font-size: 13px">
              <span>{{ b.name }}</span>
              <span class="mono">{{ b.count }}</span>
            </div>
            <div class="days-bar" style="height: 8px">
              <i :style="{ width: barWidth(b.count) + '%', background: b.color }" />
            </div>
          </div>
          <div class="muted" style="font-size: 12px; margin-top: 4px">
            共 {{ totalAlerts }} 条未处理
          </div>
        </div>
        <div style="flex: 2">
          <div class="notice info" style="margin-bottom: 10px">
            <el-icon><InfoFilled /></el-icon>
            <span>{{ alerts.suggestion || '优先处理已过期与证书过期，再按有效期先后处理临期预警' }}</span>
          </div>
          <div v-if="alerts.top_critical?.length">
            <div class="section-label">严重预警</div>
            <div
              v-for="a in alerts.top_critical.slice(0, 3)"
              :key="a.id"
              style="padding: 6px 0; border-bottom: 1px solid var(--line); font-size: 13px"
            >
              <el-tag size="small" :type="SEVERITY_TAG[a.severity]" style="margin-right: 6px">
                {{ ALERT_TYPE_NAME[a.alert_type] || a.alert_type }}
              </el-tag>
              <span>{{ a.message }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="row" style="margin-top: 16px">
      <!-- 到期预警 -->
      <div class="card">
        <div class="card-title">
          到期预警
          <span class="sub">90 天内，含已过期</span>
        </div>
        <el-table :data="expiryTop" size="small" stripe>
          <el-table-column label="标准物质" min-width="170">
            <template #default="{ row }">
              <div>{{ row.material_name }}</div>
              <div class="cell-sub mono">{{ row.material_code }} · 批次 {{ row.batch_no }}</div>
            </template>
          </el-table-column>
          <el-table-column label="有效期" width="110">
            <template #default="{ row }">{{ date(row.expiry_date) }}</template>
          </el-table-column>
          <el-table-column label="剩余" width="110">
            <template #default="{ row }">
              <el-tag size="small" :type="daysText(row.days_to_expiry).type">
                {{ daysText(row.days_to_expiry).text }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="90" align="right">
            <template #default="{ row }">
              <span v-if="row.quantity_status === 'pending_count'" class="muted">待盘点</span>
              <span v-else>{{ qty(row.quantity) }}</span>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="!expiryTop.length" class="empty">暂无到期预警</div>
        <div style="margin-top: 10px; text-align: right">
          <button class="link-btn" @click="router.push('/alerts')">查看全部 →</button>
        </div>
      </div>

      <!-- 低库存 + 设备 -->
      <div>
        <div class="card">
          <div class="card-title">
            低库存预警
            <span class="sub">仅已盘点确认的库存参与</span>
          </div>
          <div v-if="!lowStock.length" class="empty">暂无低库存</div>
          <div
            v-for="s in lowStock"
            :key="s.stock_id"
            style="display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--line)"
          >
            <div>
              <div style="font-size: 13px">{{ s.material_name }}</div>
              <div class="cell-sub mono">{{ s.material_code }} · 批次 {{ s.batch_no }}</div>
            </div>
            <div style="text-align: right">
              <el-tag size="small" type="danger">现 {{ qty(s.quantity) }} / 下限 {{ qty(s.min_quantity) }}</el-tag>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-title">
            设备证书预警
            <span class="sub">考核证书 ≠ 校准有效期</span>
          </div>
          <div v-if="!deviceAlerts.length" class="empty">暂无设备证书预警</div>
          <div
            v-for="d in deviceAlerts"
            :key="d.device_id"
            style="display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--line)"
          >
            <div>
              <div style="font-size: 13px">{{ d.device_name }}</div>
              <div class="cell-sub">考核证书至 {{ date(d.cert_valid_to, '待补录') }} · 保管 {{ text(d.manager) }}</div>
            </div>
            <el-tag size="small" :type="daysText(d.days_to_expiry).type">
              {{ daysText(d.days_to_expiry).text }}
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <!-- 最近流水 -->
    <div class="card" style="margin-top: 16px">
      <div class="card-title">
        最近库存变动
        <span class="sub">append-only，不可修改删除</span>
      </div>
      <el-table :data="recentLogs" size="small" stripe>
        <el-table-column prop="created_at" label="时间" width="160" />
        <el-table-column label="类型" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="CHANGE_TYPE_TAG[row.change_type] || 'info'">
              {{ row.change_type_name || CHANGE_TYPE_NAME[row.change_type] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="标准物质" min-width="180">
          <template #default="{ row }">
            <span>{{ row.material_name || '—' }}</span>
            <span class="muted mono" style="margin-left: 6px">批次 {{ row.batch_no || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="变动" width="150" align="right">
          <template #default="{ row }">
            <span class="mono">{{ qty(row.before_quantity) }} → {{ qty(row.after_quantity) }}</span>
            <span class="muted" style="margin-left: 4px">{{ row.quantity_unit || '' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="经手人" width="90">
          <template #default="{ row }">{{ text(row.handled_by || row.operator) }}</template>
        </el-table-column>
        <el-table-column label="用途/原因" min-width="150">
          <template #default="{ row }">{{ text(row.purpose || row.reason) }}</template>
        </el-table-column>
      </el-table>
      <div v-if="!recentLogs.length" class="empty">暂无流水</div>
    </div>
  </div>
</template>
