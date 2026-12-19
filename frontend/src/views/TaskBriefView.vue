<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api'
import { qty, text, date, daysText, today } from '../utils/format'
import {
  BRIEF_STATUS_NAME, BRIEF_STATUS_TAG, BRIEF_STATUS_HINT,
  CALIBRATION_NAME, CALIBRATION_TAG, VERIFY_NAME, VERIFY_TAG, QTY_STATUS_NAME,
  CONTAINER_STATUS_NAME, CONC_STATUS_NAME, CONC_STATUS_TAG, REQUIREMENT_NAME
} from '../utils/dict'

const loading = ref(false)
const projects = ref([])
const projectId = ref(null)
const plannedDate = ref(today())
const taskQuantity = ref(1)
const brief = ref(null)
const ran = ref(false)

const materialExpand = ref([])
const deviceExpand = ref([])

async function load() {
  loading.value = true
  try {
    projects.value = await api.projects({})
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

async function run() {
  if (!projectId.value) return
  loading.value = true
  try {
    brief.value = await api.projectTaskBrief(projectId.value, {
      planned_date: plannedDate.value,
      task_quantity: taskQuantity.value
    })
    materialExpand.value = []
    deviceExpand.value = []
    ran.value = true
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

/** 建议采购跳转 */
function goPurchase() {
  window.location.hash = '#/purchase'
}

onMounted(async () => {
  await load()
  // 默认选中第一个，方便演示
  if (projects.value.length) {
    projectId.value = projects.value[0].id
    run()
  }
})
</script>

<template>
  <div>
    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        任务一查：输入检定项目 + 计划日期 + 任务数量，系统按计划日期逐项核查
        物质（核验、效期、库存、单位、浓度）与配套设备（校准、考核证书），给出
        「能不能开展」的明确结论与原因。数量不足会给出 FEFO 分配方案和采购建议入口。
      </div>
    </div>

    <el-card shadow="never" class="query-card">
      <div style="display: flex; gap: 12px; flex-wrap: wrap; align-items: center">
        <el-select v-model="projectId" filterable placeholder="选择检定项目" style="width: 300px">
          <el-option v-for="p in projects" :key="p.id" :label="`${p.code || ''} ${p.name}`" :value="p.id">
            <span>{{ p.name }}</span>
            <span class="cell-sub mono" style="margin-left: 8px">{{ p.code }}</span>
          </el-option>
        </el-select>
        <el-date-picker v-model="plannedDate" type="date" value-format="YYYY-MM-DD" placeholder="计划日期" style="width: 160px" />
        <div style="display: flex; align-items: center; gap: 6px">
          <span class="muted">任务数量</span>
          <el-input-number v-model="taskQuantity" :min="1" :max="999" style="width: 110px" />
        </div>
        <el-button type="primary" :loading="loading" @click="run">
          <el-icon style="margin-right: 4px"><Search /></el-icon>开始核查
        </el-button>
      </div>
    </el-card>

    <template v-if="brief && ran">
      <!-- 总结论 -->
      <el-card shadow="never" style="margin-top: 16px">
        <template #header>
          <div style="display: flex; align-items: center; justify-content: space-between">
            <div>
              <el-tag :type="brief.task_ready ? 'success' : 'danger'" size="large" effect="dark">
                {{ brief.task_ready ? '✓ 任务可以开展' : '✗ 任务暂不可开展' }}
              </el-tag>
              <span style="margin-left: 12px; font-size: 13px" class="muted">
                {{ brief.project?.name }} · 计划日期 {{ brief.planned_date }} · {{ brief.task_quantity }} 台/次
              </span>
            </div>
            <el-button v-if="!brief.task_ready" size="small" type="warning" plain @click="goPurchase">查看采购建议 →</el-button>
          </div>
        </template>
        <div v-if="brief.task_ready" class="notice ok" style="margin-bottom: 0">
          <el-icon><CircleCheckFilled /></el-icon>
          <div>{{ brief.summary }}</div>
        </div>
        <div v-else class="notice danger" style="margin-bottom: 12px">
          <el-icon><CircleCloseFilled /></el-icon>
          <div>
            <div style="font-weight: 600">存在以下阻断原因：</div>
            <ul class="reason-list block">
              <li v-for="(r, i) in brief.block_reasons" :key="i">{{ r }}</li>
            </ul>
          </div>
        </div>
        <div v-if="brief.ready_reasons.length" class="notice ok">
          <el-icon><CircleCheckFilled /></el-icon>
          <div>
            <ul class="reason-list ready" style="margin: 0">
              <li v-for="(r, i) in brief.ready_reasons" :key="i">{{ r }}</li>
            </ul>
          </div>
        </div>
      </el-card>

      <!-- 物质核查明细 -->
      <div class="section-label">物质核查（{{ brief.materials.length }} 项）</div>
      <el-table :data="brief.materials" v-loading="loading" stripe>
        <el-table-column type="expand">
          <template #default="{ row }">
            <div style="padding: 6px 16px 14px">
              <div v-if="row.recommend_reason" class="notice ok" style="margin-bottom: 10px">
                <el-icon><MagicStick /></el-icon>
                <div>{{ row.recommend_reason }}</div>
              </div>

              <!-- 分配方案 -->
              <template v-if="row.status === 'sufficient' && row.allocation_plan?.length">
                <div style="font-weight: 600; margin: 8px 0 6px; font-size: 13px">FEFO 分配方案（需求 {{ qty(row.required_quantity) }} {{ row.usage_unit || '' }}）</div>
                <el-table :data="row.allocation_plan" size="small" border>
                  <el-table-column label="来源" min-width="180">
                    <template #default="{ row: p }">{{ p.note }}</template>
                  </el-table-column>
                  <el-table-column label="数量" width="120">
                    <template #default="{ row: p }">{{ qty(p.quantity) }} {{ p.quantity_unit }}</template>
                  </el-table-column>
                </el-table>
              </template>

              <!-- 批次明细 -->
              <div style="font-weight: 600; margin: 12px 0 6px; font-size: 13px">批次明细</div>
              <el-table :data="row.batches" size="small" border>
                <el-table-column label="批号" width="120">
                  <template #default="{ row: b }"><span class="mono">{{ b.batch_no }}</span></template>
                </el-table-column>
                <el-table-column label="有效期" width="200">
                  <template #default="{ row: b }">
                    <span :class="b.expired ? 'text-danger' : ''">{{ date(b.expiry_date, '待补录') }}</span>
                    <div class="cell-sub">{{ daysText(b.days_to_expiry) }}</div>
                  </template>
                </el-table-column>
                <el-table-column label="库存" width="90">
                  <template #default="{ row: b }">
                    {{ qty(b.quantity) }} 瓶
                    <el-tag v-if="b.quantity_status === 'pending_count'" size="small" type="info">{{ QTY_STATUS_NAME.pending_count }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="可用" width="90">
                  <template #default="{ row: b }">
                    <el-tag :type="b.usable ? 'success' : 'danger'" size="small">{{ b.usable ? '可用' : '不可用' }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="原因" min-width="220">
                  <template #default="{ row: b }">
                    <span v-if="b.usable" class="text-ok">满足核验/效期/库存条件</span>
                    <ul v-else class="reason-list block" style="margin: 0">
                      <li v-for="(r, i) in b.unusable_reasons" :key="i">{{ r }}</li>
                    </ul>
                  </template>
                </el-table-column>
              </el-table>

              <!-- 容器明细 -->
              <template v-if="row.containers?.length">
                <div style="font-weight: 600; margin: 12px 0 6px; font-size: 13px">容器明细</div>
                <el-table :data="row.containers" size="small" border>
                  <el-table-column label="容器" width="130">
                    <template #default="{ row: c }"><span class="mono">{{ c.container_code }}</span></template>
                  </el-table-column>
                  <el-table-column label="状态" width="90">
                    <template #default="{ row: c }">{{ CONTAINER_STATUS_NAME[c.status] || c.status_name }}</template>
                  </el-table-column>
                  <el-table-column label="余量" width="100">
                    <template #default="{ row: c }">{{ qty(c.remaining_quantity) }} {{ c.quantity_unit }}</template>
                  </el-table-column>
                  <el-table-column label="实际截止" width="110">
                    <template #default="{ row: c }">{{ date(c.effective_expiry_date, '—') }}</template>
                  </el-table-column>
                  <el-table-column label="可用" width="80">
                    <template #default="{ row: c }">
                      <el-tag :type="c.usable ? 'success' : 'danger'" size="small">{{ c.usable ? '是' : '否' }}</el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="原因" min-width="200">
                    <template #default="{ row: c }">
                      <ul v-if="!c.usable" class="reason-list block" style="margin: 0">
                        <li v-for="(r, i) in c.unusable_reasons" :key="i">{{ r }}</li>
                      </ul>
                      <span v-else class="text-ok">可用</span>
                    </template>
                  </el-table-column>
                </el-table>
              </template>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="标准物质" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <div>{{ row.material_name }}</div>
            <div class="cell-sub mono">{{ row.material_code }}</div>
          </template>
        </el-table-column>
        <el-table-column label="需求" width="100">
          <template #default="{ row }">
            <span v-if="row.required_quantity !== null && row.required_quantity !== undefined">
              {{ qty(row.required_quantity) }} {{ row.usage_unit || '' }}
            </span>
            <span v-else class="muted">未配置</span>
          </template>
        </el-table-column>
        <el-table-column label="可用量" width="100">
          <template #default="{ row }">
            <span v-if="row.available_quantity !== null">{{ qty(row.available_quantity) }} {{ row.usage_unit || '瓶' }}</span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="浓度要求" width="200">
          <template #default="{ row }">
            <template v-if="row.concentration_requirement">
              <el-tag :type="CONC_STATUS_TAG[row.concentration_status] || 'info'" size="small">
                {{ CONC_STATUS_NAME[row.concentration_status] || row.concentration_status }}
              </el-tag>
              <span class="cell-sub mono" style="margin-left: 6px">{{ row.concentration_requirement }}</span>
            </template>
            <span v-else class="muted">未配置</span>
          </template>
        </el-table-column>
        <el-table-column label="推荐批次" width="150">
          <template #default="{ row }">
            <span v-if="row.recommended_batch_id" class="mono">
              #{{ row.recommended_batch_id }}<span v-if="row.recommended_container_id"> / 容器#{{ row.recommended_container_id }}</span>
            </span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="核查结论" min-width="260">
          <template #default="{ row }">
            <el-tag :type="BRIEF_STATUS_TAG[row.status] || 'info'" size="small" style="margin-right: 6px">
              {{ BRIEF_STATUS_NAME[row.status] || row.status }}
            </el-tag>
            <span class="muted" style="font-size: 12px">{{ BRIEF_STATUS_HINT[row.status] }}</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- 设备核查明细 -->
      <div class="section-label">配套设备核查（{{ brief.devices?.length || 0 }} 项）</div>
      <el-table :data="brief.devices || []" v-loading="loading" stripe>
        <el-table-column label="设备" min-width="200" show-overflow-tooltip prop="name" />
        <el-table-column label="校准/检定" width="240">
          <template #default="{ row }">
            <el-tag :type="CALIBRATION_TAG[row.calibration_status]" size="small" style="margin-right: 6px">
              {{ CALIBRATION_NAME[row.calibration_status] }}
            </el-tag>
            <span class="muted" style="font-size: 12px">{{ row.calibration_note }}</span>
          </template>
        </el-table-column>
        <el-table-column label="考核证书" width="220">
          <template #default="{ row }">
            <el-tag :type="row.device_cert_ok ? 'success' : 'danger'" size="small" style="margin-right: 6px">
              {{ row.device_cert_ok ? '有效' : '已过期' }}
            </el-tag>
            <span class="muted" style="font-size: 12px">{{ row.device_cert_note }}</span>
          </template>
        </el-table-column>
        <el-table-column label="校准到期" width="110">
          <template #default="{ row }">
            <span :class="row.calibration_status === 'expired' ? 'text-danger' : ''">{{ date(row.next_verification_date, '待补录') }}</span>
          </template>
        </el-table-column>
        <el-table-column label="管理员" prop="manager" width="90" />
        <el-table-column label="位置" prop="location" width="120" />
        <template #empty>
          <div class="empty">该项目未关联配套设备</div>
        </template>
      </el-table>
    </template>

    <el-empty v-else-if="!loading" description="选择项目后开始核查" style="margin-top: 40px" />
  </div>
</template>
