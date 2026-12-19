<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'
import { qty, text, date } from '../utils/format'
import { RISK_NAME, RISK_TAG, DATA_STATUS_NAME } from '../utils/dict'
import { can, denyText } from '../utils/perm'

const loading = ref(false)
const rows = ref([])
const windowDays = ref(180)
const leadDays = ref(90)
const safetyDays = ref(30)
const materialId = ref(0)
const materials = ref([])

async function load() {
  loading.value = true
  try {
    const [list, ms] = await Promise.all([
      api.purchaseSuggestions({
        window_days: windowDays.value,
        lead_days: leadDays.value,
        safety_days: safetyDays.value,
        material_id: materialId.value
      }),
      api.materials({})
    ])
    rows.value = list
    materials.value = ms
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const toBuy = computed(() => rows.value.filter((r) => Number(r.suggested_qty) > 0))
const highRisk = computed(() => rows.value.filter((r) => r.risk_level === 'high'))

async function createTransit(r) {
  try {
    await ElMessageBox.confirm(
      `登记采购在途：${r.material_name}，数量 ${r.suggested_qty} 瓶？到货入库时将核减在途量。`,
      '登记在途',
      { type: 'info' }
    )
    await api.createInTransit({
      material_id: r.material_id,
      quantity: String(r.suggested_qty),
      unit: '瓶',
      po_no: null,
      expected_date: r.suggested_date,
      remark: '由采购建议一键登记'
    })
    ElMessage.success('已登记在途，采购建议将扣减在途量')
    load()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

async function loadTransit() {
  try {
    const t = await api.inTransit()
    ElMessage({
      type: 'info',
      message: `当前在途 ${t.length} 条，点击「在途清单」查看`,
      duration: 2000
    })
  } catch {
    /* 拦截器已提示 */
  }
}

const transit = ref([])
const transitDialog = ref(false)
async function openTransit() {
  try {
    transit.value = await api.inTransit()
    transitDialog.value = true
  } catch {
    /* 拦截器已提示 */
  }
}

async function arrive(t) {
  try {
    await ElMessageBox.confirm(`确认「${t.material_name}」${t.quantity} 瓶已到货？到货后请到库存台账执行入库。`, '确认到货', { type: 'info' })
    await api.arriveInTransit(t.id)
    ElMessage.success('已标记到货，请到库存台账入库')
    openTransit()
  } catch {
    /* 取消或拦截器已提示 */
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <div style="display: flex; align-items: center; gap: 6px">
        <span class="muted">统计窗口</span>
        <el-input-number v-model="windowDays" :min="30" :max="365" :step="30" style="width: 110px" />
        <span class="muted">天</span>
      </div>
      <div style="display: flex; align-items: center; gap: 6px">
        <span class="muted">采购提前期</span>
        <el-input-number v-model="leadDays" :min="7" :max="180" style="width: 100px" />
        <span class="muted">天</span>
      </div>
      <div style="display: flex; align-items: center; gap: 6px">
        <span class="muted">安全库存</span>
        <el-input-number v-model="safetyDays" :min="0" :max="90" style="width: 90px" />
        <span class="muted">天</span>
      </div>
      <el-select v-model="materialId" style="width: 220px" filterable clearable placeholder="全部物质">
        <el-option label="全部物质" :value="0" />
        <el-option v-for="m in materials" :key="m.id" :label="`${m.code} ${m.name}`" :value="m.id" />
      </el-select>
      <el-button type="primary" :loading="loading" @click="load">重算建议</el-button>
      <div style="flex: 1" />
      <el-button @click="openTransit">
        <el-icon style="margin-right: 4px"><Van /></el-icon>在途清单（{{ transit.length }}）
      </el-button>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        建议量 = 日均消耗 × 提前期 + 日均消耗 × 安全库存 − 可消耗有效库存（扣除 30 天内临期部分）− 在途量，
        按包装规格向上取整。无领用历史或库存待盘点时不出数字，只给数据状态提示，避免拍脑袋采购。
      </div>
    </div>

    <div class="stat-grid" style="margin-bottom: 16px">
      <div class="stat" :class="toBuy.length ? 'warn' : 'ok'">
        <div class="stat-label">建议采购物质数</div>
        <div class="stat-value">{{ toBuy.length }}</div>
        <div class="stat-hint">共 {{ rows.length }} 种在管物质</div>
      </div>
      <div class="stat" :class="highRisk.length ? 'danger' : ''">
        <div class="stat-label">高风险（可用库存为 0）</div>
        <div class="stat-value">{{ highRisk.length }}</div>
        <div class="stat-hint">有历史消耗但可用量为 0</div>
      </div>
      <div class="stat">
        <div class="stat-label">建议总量</div>
        <div class="stat-value">{{ toBuy.reduce((a, r) => a + Number(r.suggested_qty), 0) }}</div>
        <div class="stat-hint">瓶（按建议数量合计）</div>
      </div>
    </div>

    <el-card shadow="never">
      <template #header><span style="font-weight: 600">采购建议明细</span></template>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column type="expand">
          <template #default="{ row }">
            <div style="padding: 4px 16px 14px">
              <div class="muted" style="line-height: 1.9; font-size: 13px">
                <template v-if="row.reason">
                  <div v-for="(seg, i) in String(row.reason).split('；')" :key="i">· {{ seg }}</div>
                </template>
                <template v-else>无说明</template>
              </div>
              <div class="cell-sub" style="margin-top: 8px">
                窗口内已用 {{ qty(row.used_in_window) }} 瓶 / {{ row.window_days }} 天 · 日均 {{ row.daily_avg }} 瓶/天 ·
                可消耗有效库存 {{ qty(row.consumable_cover) }} 瓶 · 在途 {{ qty(row.in_transit) }} 瓶
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="标准物质" min-width="210" show-overflow-tooltip>
          <template #default="{ row }">
            <div>{{ row.material_name }}</div>
            <div class="cell-sub mono">{{ row.material_code }}</div>
          </template>
        </el-table-column>
        <el-table-column label="建议采购" width="100">
          <template #default="{ row }">
            <span v-if="Number(row.suggested_qty) > 0" class="text-warn" style="font-weight: 600; font-size: 16px">
              {{ qty(row.suggested_qty) }} 瓶
            </span>
            <span v-else class="muted">暂不需要</span>
          </template>
        </el-table-column>
        <el-table-column label="建议下单" width="110">
          <template #default="{ row }">
            <span v-if="row.suggested_date">{{ date(row.suggested_date) }}</span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="风险" width="80">
          <template #default="{ row }">
            <el-tag :type="RISK_TAG[row.risk_level]" size="small">{{ RISK_NAME[row.risk_level] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="可用库存" width="90">
          <template #default="{ row }">
            <span :class="row.shortage ? 'text-danger' : ''">{{ qty(row.usable_stock) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="日均消耗" width="110">
          <template #default="{ row }">
            <span v-if="row.data_status === 'ok'">{{ row.daily_avg }} 瓶/天</span>
            <span v-else class="muted">{{ DATA_STATUS_NAME[row.data_status] || row.data_status }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="Number(row.suggested_qty) > 0"
              link type="primary" size="small" :disabled="!can('purchaseWrite')"
              @click="createTransit(row)"
            >登记在途</el-button>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <template #empty>
          <div class="empty">暂无建议</div>
        </template>
      </el-table>
    </el-card>

    <el-dialog v-model="transitDialog" title="采购在途清单" width="640px">
      <el-table :data="transit" stripe>
        <el-table-column label="标准物质" min-width="180" show-overflow-tooltip prop="material_name" />
        <el-table-column label="数量" width="80">
          <template #default="{ row }">{{ qty(row.quantity) }} {{ row.unit }}</template>
        </el-table-column>
        <el-table-column label="采购单号" width="130">
          <template #default="{ row }"><span class="mono">{{ text(row.po_no) }}</span></template>
        </el-table-column>
        <el-table-column label="预计到货" width="105">
          <template #default="{ row }">{{ date(row.expected_date) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.status === 'in_transit' ? 'warning' : 'success'" size="small">
              {{ row.status === 'in_transit' ? '在途' : '已到货' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90">
          <template #default="{ row }">
            <el-button v-if="row.status === 'in_transit'" link type="success" size="small" @click="arrive(row)">到货</el-button>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <template #empty><div class="empty">无在途记录</div></template>
      </el-table>
    </el-dialog>
  </div>
</template>
