<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { text, datetime } from '../utils/format'

const loading = ref(false)
const list = ref([])
const actions = ref([])
const actionFilter = ref('')
const targetFilter = ref('')
const userFilter = ref('')
const requestIdFilter = ref('')

async function load() {
  loading.value = true
  try {
    const params = {}
    if (actionFilter.value) params.action = actionFilter.value
    if (targetFilter.value) params.target_type = targetFilter.value
    if (userFilter.value) params.username = userFilter.value
    if (requestIdFilter.value) params.request_id = requestIdFilter.value
    const [logs, acts] = await Promise.all([api.auditLogs(params), api.auditActions()])
    list.value = logs
    actions.value = acts
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

const visible = computed(() => list.value)

function reset() {
  actionFilter.value = ''
  targetFilter.value = ''
  userFilter.value = ''
  requestIdFilter.value = ''
  load()
}

const targetTypes = ['material', 'batch', 'stock', 'container', 'certificate', 'user', 'project', 'device', 'alert', 'purchase']

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <el-select v-model="actionFilter" style="width: 220px" filterable clearable placeholder="按操作类型" @change="load">
        <el-option v-for="a in actions" :key="a" :label="a" :value="a" />
      </el-select>
      <el-select v-model="targetFilter" style="width: 150px" clearable placeholder="按对象类型" @change="load">
        <el-option v-for="t in targetTypes" :key="t" :label="t" :value="t" />
      </el-select>
      <el-input v-model="userFilter" placeholder="按操作人" clearable style="width: 150px" @keyup.enter="load" @clear="load" />
      <el-input v-model="requestIdFilter" placeholder="按 request_id（幂等排查）" clearable style="width: 260px" @keyup.enter="load" @clear="load">
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="reset">重置</el-button>
    </div>

    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        操作审计：全部写操作记录 before/after 快照、request_id 与来源（web / agent / scheduler）。
        用 request_id 可回溯幂等冲突：同键重复提交在审计里表现为同一键的两条记录（第二条带 duplicate 语义）。
      </div>
    </div>

    <el-card shadow="never">
      <el-table :data="visible" v-loading="loading" stripe size="small">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div style="padding: 8px 16px; display: flex; gap: 24px; flex-wrap: wrap">
              <div style="min-width: 320px">
                <div class="cell-sub" style="margin-bottom: 4px">变更前</div>
                <div class="mono" style="font-size: 12px; background: #fafbfd; padding: 8px; border-radius: 6px; word-break: break-all">
                  {{ row.before_data || '（新建，无前值）' }}
                </div>
              </div>
              <div style="min-width: 320px">
                <div class="cell-sub" style="margin-bottom: 4px">变更后</div>
                <div class="mono" style="font-size: 12px; background: #f0fdf4; padding: 8px; border-radius: 6px; word-break: break-all">
                  {{ row.after_data || '（删除）' }}
                </div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="时间" width="160">
          <template #default="{ row }">{{ datetime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200">
          <template #default="{ row }"><span class="mono">{{ row.action }}</span></template>
        </el-table-column>
        <el-table-column label="操作人" width="120">
          <template #default="{ row }">{{ row.username_snapshot }}</template>
        </el-table-column>
        <el-table-column label="来源" width="90">
          <template #default="{ row }">
            <el-tag :type="row.source === 'agent' ? 'warning' : row.source === 'scheduler' ? 'info' : 'primary'" size="small" effect="plain">
              {{ row.source || 'web' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="对象" width="130">
          <template #default="{ row }">
            <span class="mono">{{ row.target_type }}{{ row.target_id !== null && row.target_id !== undefined ? ':' + row.target_id : '' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="request_id" width="180" show-overflow-tooltip>
          <template #default="{ row }"><span class="mono muted" style="font-size: 12px">{{ row.request_id || '—' }}</span></template>
        </el-table-column>
        <el-table-column label="原因" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ text(row.reason) }}</template>
        </el-table-column>
      </el-table>
      <div class="muted" style="margin-top: 10px; font-size: 12px">共 {{ visible.length }} 条（默认最近 200 条）</div>
    </el-card>
  </div>
</template>
