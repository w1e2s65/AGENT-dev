<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { qty } from '../utils/format'
import { sumSameUnit } from '../utils/format'

const loading = ref(false)
const consumption = ref([])
const byProject = ref([])
const byOperator = ref([])
const byBatch = ref([])

async function load() {
  loading.value = true
  try {
    const [c, bp, bo, bb] = await Promise.all([
      api.statsConsumption(),
      api.statsByProject(),
      api.statsByOperator(),
      api.statsByBatch()
    ])
    consumption.value = c
    byProject.value = bp
    byOperator.value = bo
    byBatch.value = bb
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

/** 月度消耗柱状图（纯 CSS，答辩演示足够） */
const chart = computed(() => {
  const rows = consumption.value
  const max = Math.max(1, ...rows.map((r) => Math.max(Number(r.in_qty), Number(r.out_qty))))
  return rows.map((r) => ({
    month: r.month,
    inH: (Number(r.in_qty) / max) * 100,
    outH: (Number(r.out_qty) / max) * 100,
    inQty: Number(r.in_qty),
    outQty: Number(r.out_qty)
  }))
})

const totalIn = computed(() => sumSameUnit(consumption.value, (r) => r.in_qty, () => '瓶'))
const totalOut = computed(() => sumSameUnit(consumption.value, (r) => r.out_qty, () => '瓶'))

onMounted(load)
</script>

<template>
  <div>
    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        消耗统计：近 6 个月入库/领用/报废月度走势，按项目、按操作员、按批次的用量分布。
        演示库使用自身 demo 流水计算；真实库统计自动排除 demo 数据。
      </div>
    </div>

    <div class="stat-grid" style="margin-bottom: 16px">
      <div class="stat ok">
        <div class="stat-label">近 6 个月入库</div>
        <div class="stat-value">{{ totalOut === null ? '—' : qty(consumption.reduce((a, r) => a + Number(r.in_qty), 0)) }}</div>
        <div class="stat-hint">瓶</div>
      </div>
      <div class="stat danger">
        <div class="stat-label">近 6 个月领用</div>
        <div class="stat-value">{{ qty(consumption.reduce((a, r) => a + Number(r.out_qty), 0)) }}</div>
        <div class="stat-hint">瓶（用于检定任务）</div>
      </div>
      <div class="stat warn">
        <div class="stat-label">近 6 个月报废</div>
        <div class="stat-value">{{ qty(consumption.reduce((a, r) => a + Number(r.scrap_qty), 0)) }}</div>
        <div class="stat-hint">瓶（过期等原因）</div>
      </div>
    </div>

    <el-card shadow="never" class="card">
      <template #header><span style="font-weight: 600">月度入库 / 领用走势</span></template>
      <div class="chart" v-loading="loading">
        <div v-for="c in chart" :key="c.month" class="chart-col">
          <div class="chart-bars">
            <div class="bar in" :style="{ height: c.inH + '%' }" :title="`入库 ${c.inQty}`"></div>
            <div class="bar out" :style="{ height: c.outH + '%' }" :title="`领用 ${c.outQty}`"></div>
          </div>
          <div class="chart-label">{{ c.month }}</div>
          <div class="chart-sub">{{ c.inQty }} / {{ c.outQty }}</div>
        </div>
      </div>
      <div style="display: flex; gap: 16px; margin-top: 10px; font-size: 12px" class="muted">
        <span><i style="display: inline-block; width: 10px; height: 10px; border-radius: 2px; background: var(--brand); margin-right: 4px"></i>入库</span>
        <span><i style="display: inline-block; width: 10px; height: 10px; border-radius: 2px; background: var(--danger); margin-right: 4px"></i>领用</span>
      </div>
    </el-card>

    <div class="row" style="margin-top: 16px">
      <el-card shadow="never">
        <template #header><span style="font-weight: 600">按检定项目</span></template>
        <el-table :data="byProject" size="small" stripe>
          <el-table-column label="项目" min-width="160" prop="project_name" show-overflow-tooltip />
          <el-table-column label="累计领用" width="100">
            <template #default="{ row }">{{ qty(row.out_qty) }} 瓶</template>
          </el-table-column>
          <el-table-column label="任务次数" width="90" prop="task_count" />
        </el-table>
      </el-card>

      <el-card shadow="never">
        <template #header><span style="font-weight: 600">按操作员</span></template>
        <el-table :data="byOperator" size="small" stripe>
          <el-table-column label="经手人" min-width="110" prop="operator" />
          <el-table-column label="累计领用" width="90">
            <template #default="{ row }">{{ qty(row.out_qty) }} 瓶</template>
          </el-table-column>
          <el-table-column label="累计入库" width="90">
            <template #default="{ row }">{{ qty(row.in_qty) }} 瓶</template>
          </el-table-column>
          <el-table-column label="报废" width="70">
            <template #default="{ row }">{{ qty(row.scrap_qty) }} 瓶</template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>

    <el-card shadow="never" style="margin-top: 16px">
      <template #header><span style="font-weight: 600">按批次累计领用</span></template>
      <el-table :data="byBatch" size="small" stripe>
        <el-table-column label="物质" min-width="200" prop="material_name" show-overflow-tooltip />
        <el-table-column label="批号" width="110">
          <template #default="{ row }"><span class="mono">{{ row.batch_no }}</span></template>
        </el-table-column>
        <el-table-column label="当前库存" width="90">
          <template #default="{ row }">{{ qty(row.quantity) }} 瓶</template>
        </el-table-column>
        <el-table-column label="累计领用" width="90">
          <template #default="{ row }">{{ qty(row.out_qty) }} 瓶</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<style scoped>
.chart { display: flex; gap: 14px; align-items: flex-end; height: 220px; padding: 8px 4px 0; }
.chart-col { flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; }
.chart-bars { display: flex; gap: 6px; align-items: flex-end; flex: 1; width: 100%; justify-content: center; }
.bar { width: 22px; border-radius: 4px 4px 0 0; min-height: 2px; transition: height 0.4s; }
.bar.in { background: linear-gradient(180deg, #4d8bff, var(--brand)); }
.bar.out { background: linear-gradient(180deg, #f37777, var(--danger)); }
.chart-label { font-size: 12px; color: var(--ink-2); margin-top: 8px; font-variant-numeric: tabular-nums; }
.chart-sub { font-size: 11px; color: var(--ink-3); margin-top: 2px; }
</style>
