<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { stdValue, text, date, datetime, qty, daysText } from '../utils/format'
import {
  VERIFY_NAME, VERIFY_TAG, STATUS_NAME, STATUS_TAG, DATA_SOURCE_NAME,
  QTY_STATUS_NAME, QTY_STATUS_TAG, TRACKING_NAME, CHANGE_TYPE_NAME, CHANGE_TYPE_TAG
} from '../utils/dict'
import { can } from '../utils/perm'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const info = ref(null)
const batches = ref([])
const values = ref([])
const logs = ref([])
const components = ref(null)
const activeTab = ref('batches')

const id = computed(() => route.params.id)

async function load() {
  loading.value = true
  try {
    const [m, bs, vs, lg, comp] = await Promise.all([
      api.material(id.value),
      api.batches({ material_id: id.value }),
      // 定值取第一个批次的
      api.batches({ material_id: id.value }).then((list) =>
        list.length ? api.batchValues(list[0].id) : []
      ),
      api.stockLogs({ limit: 100 }).then((all) =>
        all.filter((l) => bs.some((b) => b.id === l.batch_id))
      ),
      api.materialComponents(id.value)
    ])
    info.value = m
    batches.value = bs
    values.value = vs
    logs.value = lg
    components.value = comp
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

/** 批次对应的库存 */
const stockMap = ref({})
async function loadStock() {
  try {
    const all = await api.stock()
    const map = {}
    for (const s of all) map[s.batch_id] = s
    stockMap.value = map
  } catch {
    /* 忽略 */
  }
}

onMounted(() => {
  load()
  loadStock()
})
watch(id, () => {
  load()
  loadStock()
})
</script>

<template>
  <div v-loading="loading">
    <div class="toolbar">
      <el-button @click="router.push('/materials')">
        <el-icon style="margin-right: 4px"><ArrowLeft /></el-icon>返回列表
      </el-button>
      <div style="flex: 1" />
      <el-button v-if="can('materialWrite')" type="primary" @click="router.push(`/materials/${id}/edit`)">
        编辑档案
      </el-button>
    </div>

    <template v-if="info">
      <!-- 基本信息 -->
      <div class="card">
        <div class="card-title">
          {{ info.name }}
          <span class="sub mono">{{ info.code || '—' }}</span>
        </div>
        <div class="field-grid">
          <div class="field"><span class="field-label">英文名称</span><span class="field-value">{{ text(info.name_en) }}</span></div>
          <div class="field"><span class="field-label">CAS 号</span><span class="field-value mono">{{ text(info.cas_no) }}</span></div>
          <div class="field"><span class="field-label">类别</span><span class="field-value">{{ text(info.category) }}</span></div>
          <div class="field">
            <span class="field-label">标准值</span>
            <span class="field-value">
              <template v-if="info.standard_value !== null && info.standard_value !== undefined">
                <span class="mono">{{ stdValue(info.standard_value) }}</span>
                <span class="muted" style="margin-left: 4px">{{ info.value_unit || '' }}</span>
              </template>
              <el-tag v-else size="small" type="warning">多组分（见组分页签）</el-tag>
            </span>
          </div>
          <div class="field">
            <span class="field-label">不确定度</span>
            <span class="field-value">
              <span v-if="info.rel_uncertainty" class="mono">{{ stdValue(info.rel_uncertainty) }}%</span>
              <span v-else class="muted">—</span>
              <span v-if="info.uncertainty_note" class="muted" style="margin-left: 6px">{{ info.uncertainty_note }}</span>
            </span>
          </div>
          <div class="field"><span class="field-label">研制单位</span><span class="field-value">{{ text(info.producer) }}</span></div>
          <div class="field"><span class="field-label">联系电话</span><span class="field-value mono">{{ text(info.producer_phone) }}</span></div>
          <div class="field"><span class="field-label">包装规格</span><span class="field-value">{{ text(info.pack_spec) }}</span></div>
          <div class="field"><span class="field-label">储存条件</span><span class="field-value">{{ text(info.storage_condition) }}</span></div>
          <div class="field"><span class="field-label">最小取样量</span><span class="field-value">{{ text(info.min_sample_amount, '未配置') }}</span></div>
          <div class="field"><span class="field-label">开瓶有效期</span><span class="field-value">{{ info.opened_shelf_life_days ? `${info.opened_shelf_life_days} 天` : '待补录' }}</span></div>
          <div class="field"><span class="field-label">库存下限</span><span class="field-value">{{ info.min_stock_quantity ? `${qty(info.min_stock_quantity)} ${info.min_stock_unit || ''}` : '未配置' }}</span></div>
          <div class="field"><span class="field-label">采购单位</span><span class="field-value">{{ text(info.purchase_unit) }}</span></div>
          <div class="field">
            <span class="field-label">核验状态</span>
            <span class="field-value">
              <el-tag size="small" :type="VERIFY_TAG[info.verification_status] || 'info'">
                {{ VERIFY_NAME[info.verification_status] || info.verification_status || '—' }}
              </el-tag>
            </span>
          </div>
          <div class="field">
            <span class="field-label">档案状态</span>
            <span class="field-value">
              <el-tag size="small" :type="STATUS_TAG[info.status] || 'info'">{{ STATUS_NAME[info.status] || '—' }}</el-tag>
            </span>
          </div>
          <div class="field"><span class="field-label">数据来源</span><span class="field-value">{{ DATA_SOURCE_NAME[info.data_source] || info.data_source || '—' }}</span></div>
          <div class="field"><span class="field-label">建档时间</span><span class="field-value">{{ datetime(info.created_at) }}</span></div>
        </div>

        <div class="section-label" style="margin-top: 18px">使用说明</div>
        <div style="font-size: 13px; line-height: 1.8">{{ text(info.usage_note, '未填写') }}</div>

        <template v-if="info.traceability_info">
          <div class="section-label">计量溯源性</div>
          <div style="font-size: 13px; line-height: 1.8">{{ info.traceability_info }}</div>
        </template>

        <template v-if="info.hazard_note">
          <div class="section-label">危险性说明</div>
          <div class="notice danger" style="margin-bottom: 0">{{ info.hazard_note }}</div>
        </template>

        <template v-if="info.remark">
          <div class="section-label">备注</div>
          <div style="font-size: 13px">{{ info.remark }}</div>
        </template>
      </div>

      <!-- 页签 -->
      <div class="card">
        <el-tabs v-model="activeTab">
          <el-tab-pane label="批次与库存" name="batches">
            <el-table :data="batches" size="small" stripe>
              <el-table-column prop="batch_no" label="批号" width="130" />
              <el-table-column label="定值日期" width="110">
                <template #default="{ row }">{{ date(row.certification_date, '待补录') }}</template>
              </el-table-column>
              <el-table-column label="有效期至" width="110">
                <template #default="{ row }">{{ date(row.expiry_date, '待补录') }}</template>
              </el-table-column>
              <el-table-column label="剩余" width="110">
                <template #default="{ row }">
                  <el-tag size="small" :type="daysText(stockMap[row.id]?.days_to_expiry).type">
                    {{ daysText(stockMap[row.id]?.days_to_expiry).text }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="数量" width="120" align="right">
                <template #default="{ row }">
                  <template v-if="stockMap[row.id]">
                    <span v-if="stockMap[row.id].quantity_status === 'pending_count'" class="muted">待盘点（未知）</span>
                    <span v-else class="mono">{{ qty(stockMap[row.id].quantity) }}</span>
                  </template>
                  <span v-else class="muted">—</span>
                </template>
              </el-table-column>
              <el-table-column label="存放位置" min-width="130">
                <template #default="{ row }">{{ text(stockMap[row.id]?.location, '未指定') }}</template>
              </el-table-column>
              <el-table-column label="管理模式" width="100">
                <template #default="{ row }">
                  {{ TRACKING_NAME[stockMap[row.id]?.tracking_mode] || '—' }}
                </template>
              </el-table-column>
              <el-table-column label="核验" width="110">
                <template #default="{ row }">
                  <el-tag size="small" :type="VERIFY_TAG[row.verification_status] || 'info'">
                    {{ VERIFY_NAME[row.verification_status] || row.verification_status || '—' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="80">
                <template #default="{ row }">
                  <el-tag size="small" :type="STATUS_TAG[row.status] || 'info'">{{ STATUS_NAME[row.status] || '—' }}</el-tag>
                </template>
              </el-table-column>
            </el-table>
            <div v-if="!batches.length" class="empty">该物质还没有批次</div>
          </el-tab-pane>

          <el-tab-pane label="批次定值" name="values">
            <div class="notice info">
              <el-icon><InfoFilled /></el-icon>
              <span>支持多组分、多波长、多温度定值；同一组分在不同条件下各占一条。</span>
            </div>
            <el-table :data="values" size="small" stripe>
              <el-table-column label="组分" width="120">
                <template #default="{ row }">{{ row.component || '—' }}</template>
              </el-table-column>
              <el-table-column label="标准值" width="130">
                <template #default="{ row }"><span class="mono">{{ stdValue(row.standard_value) }}</span></template>
              </el-table-column>
              <el-table-column prop="value_unit" label="单位" width="100" />
              <el-table-column label="不确定度" width="130">
                <template #default="{ row }">
                  <span v-if="row.uncertainty" class="mono">{{ row.uncertainty }}{{ row.uncertainty_unit || '' }}</span>
                  <span v-else class="muted">—</span>
                </template>
              </el-table-column>
              <el-table-column prop="coverage_factor" label="包含因子" width="100" />
              <el-table-column prop="wavelength" label="波长" width="110">
                <template #default="{ row }">{{ row.wavelength || '—' }}</template>
              </el-table-column>
              <el-table-column prop="temperature" label="温度" width="100">
                <template #default="{ row }">{{ row.temperature || '—' }}</template>
              </el-table-column>
              <el-table-column prop="condition_note" label="条件说明" min-width="140">
                <template #default="{ row }">{{ row.condition_note || '—' }}</template>
              </el-table-column>
            </el-table>
            <div v-if="!values.length" class="empty">暂无定值记录</div>
          </el-tab-pane>

          <el-tab-pane label="组分与证书版本" name="components">
            <div v-if="components?.note" class="notice info">
              <el-icon><InfoFilled /></el-icon>
              <span>{{ components.note }}</span>
            </div>
            <div class="section-label">现行值（参与任务判断）</div>
            <el-table :data="components?.current || []" size="small" stripe>
              <el-table-column prop="component" label="组分" width="140" />
              <el-table-column label="标准值" width="130">
                <template #default="{ row }"><span class="mono">{{ stdValue(row.standard_value) }}</span></template>
              </el-table-column>
              <el-table-column prop="value_unit" label="单位" width="100" />
              <el-table-column prop="uncertainty" label="不确定度" width="100" />
              <el-table-column prop="coverage_factor" label="包含因子" width="100" />
              <el-table-column prop="batch_no" label="批次" width="110" />
              <el-table-column prop="cert_no" label="证书编号" min-width="180" />
            </el-table>
            <div v-if="!components?.current?.length" class="empty">该物质为单一组分，无组分明细</div>

            <template v-if="components?.history?.length">
              <div class="section-label">历史值（不参与默认查询与任务判断）</div>
              <el-table :data="components.history" size="small" stripe>
                <el-table-column prop="component" label="组分" width="140" />
                <el-table-column label="标准值" width="130">
                  <template #default="{ row }"><span class="mono">{{ stdValue(row.standard_value) }}</span></template>
                </el-table-column>
                <el-table-column prop="value_unit" label="单位" width="100" />
                <el-table-column prop="batch_no" label="批次" width="110" />
                <el-table-column prop="cert_no" label="证书编号" min-width="180" />
                <el-table-column label="版本" width="90">
                  <template #default><el-tag size="small" type="info">历史</el-tag></template>
                </el-table-column>
              </el-table>
            </template>
          </el-tab-pane>

          <el-tab-pane label="使用记录" name="logs">
            <el-table :data="logs" size="small" stripe>
              <el-table-column prop="created_at" label="时间" width="160" />
              <el-table-column label="类型" width="100">
                <template #default="{ row }">
                  <el-tag size="small" :type="CHANGE_TYPE_TAG[row.change_type] || 'info'">
                    {{ row.change_type_name || CHANGE_TYPE_NAME[row.change_type] }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="batch_no" label="批号" width="120" />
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
              <el-table-column label="关联任务" width="140">
                <template #default="{ row }">{{ text(row.task) }}</template>
              </el-table-column>
            </el-table>
            <div v-if="!logs.length" class="empty">暂无使用记录</div>
          </el-tab-pane>
        </el-tabs>
      </div>
    </template>
  </div>
</template>
