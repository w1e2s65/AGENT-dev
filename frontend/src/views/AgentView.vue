<script setup>
import { ref, computed, nextTick, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { api, isMock } from '../api'
import { TOKEN_KEY, USER_KEY, API_BASE } from '../api/client'
import { currentUser } from '../utils/perm'

const messages = ref([])
const input = ref('')
const sending = ref(false)
const bodyRef = ref(null)

/** 工具调用卡片：{ name, args, ok, result } */
const toolsOf = (m) => m.tools || []

const QUICK = [
  { label: '气相色谱仪检定能开展吗？', text: '气相色谱仪检定项目 1 明天能不能做？' },
  { label: '130102 有哪些批次？效期？', text: '查一下 GBW(E) 130102 的批次和有效期' },
  { label: '什么库存不足了？', text: '现在有哪些物质库存不足？' },
  { label: '要采购什么？', text: '给我一份采购建议' },
  { label: '快过期的东西', text: '30 天内有哪些批次要过期？' },
  { label: '甲基对硫磷的消耗历史', text: '查 GBW(E) 130103 甲基对硫磷的使用记录和追溯链' },
  { label: '领 1 瓶正十六烷（FEFO）', text: '我要领用 1 瓶异辛烷中正十六烷，帮我推荐批次并出库' },
  { label: '设备校准状态', text: '配套设备的校准/检定状态都正常吗？' }
]

function pushMsg(role, text, extra = {}) {
  const m = { id: Date.now() + Math.random(), role, text, time: new Date().toTimeString().slice(0, 5), ...extra }
  messages.value.push(m)
  nextTick(() => bodyRef.value?.scrollTo({ top: bodyRef.value.scrollHeight, behavior: 'smooth' }))
  return m
}

// Agent 服务对接（详见《03_Agent服务接口约定》交接文档）
// POST /api/agent/chat，OpenAI Function Calling 风格：
//   请求 { messages:[{role,content}], user_text }，Bearer token 同数据后端
//   响应 { text, tools:[{name,args,ok,result}], confirm?:{action,...} }
// 脱机模式下由本地 mock 回答（用真实 mock 数据算，不编造），保证演示效果一致

// Agent 服务地址：默认与数据后端同源（同机 8002 演示环境），
// 独立部署时用 VITE_AGENT_BASE_URL 覆盖（.env.local，例如 http://127.0.0.1:8003）
const AGENT_BASE = import.meta.env.VITE_AGENT_BASE_URL || API_BASE
const AGENT_CHAT_URLS = [`${AGENT_BASE}/api/agent/chat`]

async function callAgent(userText) {
  const token = localStorage.getItem(TOKEN_KEY)
  const payload = {
    messages: messages.value
      .filter((m) => !m.error)
      .map((m) => ({ role: m.role === 'assistant' ? 'assistant' : 'user', content: m.text })),
    user_text: userText
  }
  const last = payload.messages[payload.messages.length - 1]
  if (last && last.role === 'user') last.content = userText

  for (const url of AGENT_CHAT_URLS) {
    try {
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(30000)
      })
      if (!res.ok) continue
      return await res.json()
    } catch {
      /* 试下一个入口 */
    }
  }
  return null
}

/** 脱机模式：用系统 API 直接回答（保证演示不依赖 Agent 服务在线） */

/** 物质定位：全编号 / 纯数字编号 / 全名 / 名称分片 / 唯一 3 字滑窗（简称），找不到返回 null */
const GENERIC_WORDS = ['标准物质', '标准', '物质', '溶液', '混合', '双组分']
function pickMaterial(all, t) {
  // 1) 完整编号（GBW(E) 130102 / GBW(E)082064）
  const code = t.match(/GBW\(E\)\s*\d+/)?.[0]?.replace(/\s+/, ' ')
  if (code) {
    const m = all.find((x) => x.code === code)
    if (m) return m
  }
  // 2) 纯数字编号（"130102 有哪些批次"）
  const numOnly = t.match(/(?<![\d.])(\d{6})(?![\d.])/)
  if (numOnly) {
    const m = all.find((x) => (x.code || '').includes(numOnly[1]))
    if (m) return m
  }
  // 3) 全名包含
  const full = all.find((x) => x.name && t.includes(x.name))
  if (full) return full
  // 4) 名称分片（按分隔符切开，≥3 字片段出现在问题里）
  const part = all.find((x) => (x.name || '').split(/[（）(/、,，]/).some((seg) => seg.trim().length >= 3 && t.includes(seg.trim())))
  if (part) return part
  // 5) 唯一 3 字滑窗（如简称"胆固醇"）；泛称词过滤；多候选宁追问
  const byWindow = all.filter((x) => {
    const n = x.name || ''
    for (let i = 0; i + 3 <= n.length; i++) {
      const w = n.slice(i, i + 3)
      if (!GENERIC_WORDS.some((g) => g.includes(w)) && t.includes(w)) return true
    }
    return false
  })
  return byWindow.length === 1 ? byWindow[0] : null
}

async function localAnswer(userText) {
  const t = userText
  const tools = []

  // 1) 任务可行性
  const briefMatch = t.match(/气相|液相|能不能|能否|可不可以|能不能开展|任务/)
  if (briefMatch && /能不能|能否|可不可|能不能开展|明天|今天|开展|做/.test(t + '能不能')) {
    const projects = await api.projects({})
    const p = /液相/.test(t) ? projects.find((x) => x.name.includes('液相')) : projects.find((x) => x.name.includes('气相')) || projects[0]
    if (p) {
      const brief = await api.projectTaskBrief(p.id, {})
      tools.push({ name: 'get_project_task_brief', args: { project_id: p.id }, ok: true, result: { task_ready: brief.task_ready } })
      if (brief.task_ready) {
        return {
          text: `「${p.name}」任务核查：✅ 可以开展。\n` + brief.ready_reasons.map((r) => '· ' + r).join('\n'),
          tools
        }
      }
      return {
        text: `「${p.name}」任务核查：❌ 暂不可开展。\n阻断原因：\n` + brief.block_reasons.map((r) => '· ' + r).join('\n'),
        tools
      }
    }
  }

  // 2) 批次/效期查询：放最后兜底（在 3-8 更特异的意图之后），
  //    否则"有哪些批次要过期/…的追溯链"这类问题会被"批次/编号"关键词劫持
  const OUT_RE = /领用|领一瓶|领\s*\d+|出库|拿一瓶|拿\s*\d+/
  const codeMatch = t.match(/GBW\(E\)\s*\d+/)

  // 3) 库存不足
  if (/库存不足|缺货|不够|不足/.test(t)) {
    const suggestions = await api.purchaseSuggestions({})
    const bad = suggestions.filter((r) => r.risk_level !== 'none' && r.risk_level !== 'low')
    const stockAlerts = await api.stockAlerts()
    tools.push({ name: 'get_low_stock_alerts', args: {}, ok: true, result: { count: stockAlerts.length } })
    const lines = stockAlerts.map((s) => `· ${s.material_name}（批 ${s.batch_no}）：库存 ${s.quantity} ≤ 下限 ${s.min_quantity}`)
    const short = bad.filter((r) => r.shortage).map((r) => `· ${r.material_name}：可用库存 0`)
    return { text: `低库存预警 ${stockAlerts.length} 条：\n` + (lines.join('\n') || '无') + (short.length ? '\n\n可用库存为 0：\n' + short.join('\n') : ''), tools }
  }

  // 4) 采购建议
  if (/采购|补货|买/.test(t)) {
    const rows = await api.purchaseSuggestions({})
    tools.push({ name: 'get_purchase_suggestions', args: {}, ok: true, result: { count: rows.length } })
    const toBuy = rows.filter((r) => Number(r.suggested_qty) > 0)
    if (!toBuy.length) return { text: '当前没有需要采购的物质（可用库存均满足消耗预测）。', tools }
    return {
      text: '建议采购：\n' + toBuy.map((r) => `· ${r.material_name}：${r.suggested_qty} 瓶（风险 ${r.risk_level}，建议 ${r.suggested_date || '尽快'} 下单）`).join('\n'),
      tools
    }
  }

  // 5) 临期
  if (/过期|临期|快到期|要到期/.test(t)) {
    const alerts = await api.expiryAlerts(30)
    tools.push({ name: 'get_expiry_alerts', args: { days: 30 }, ok: true, result: { count: alerts.length } })
    if (!alerts.length) return { text: '30 天内没有需要关注的临期批次。', tools }
    return {
      text: '30 天内到期：\n' + alerts.map((a) => `· ${a.material_name}（批 ${a.batch_no}）：${a.days_to_expiry} 天后到期，库存 ${a.quantity} 瓶`).join('\n'),
      tools
    }
  }

  // 6) 消耗历史/追溯
  if (/消耗|使用记录|历史|追溯/.test(t)) {
    const all = await api.materials({})
    const m = pickMaterial(all, t)
    if (!m) return { text: '没有找到对应物质，请说明物质名称或编号。', tools }
    tools.push({ name: 'get_material_trace', args: { material_id: m.id }, ok: true, result: {} })
    const trace = await api.materialTrace(m.id)
    const logs = trace.stock_logs.slice(0, 6)
    return {
      text: `「${m.name}」追溯摘要：\n· ${trace.batches.length} 个批次，${trace.certificates.length} 份证书\n最近流水：\n` +
        logs.map((l) => `· ${l.created_at?.slice(0, 10)} ${l.change_type_name} ${l.quantity}${l.quantity_unit}（${l.handled_by || l.operator}）`).join('\n'),
      tools
    }
  }

  // 7) 领用（写操作，须确认）
  if (OUT_RE.test(t)) {
    // 物质定位（编号/全名/分片/唯一简称，见 pickMaterial）
    const all = await api.materials({})
    const m = pickMaterial(all, t)
    if (!m) return { text: '没有找到对应物质，请说明物质名称或编号。', tools }
    // FEFO：找可用批次
    const stock = await api.stock({ keyword: m.name })
    const usable = stock.filter((s) => s.quantity > 0 && s.days_to_expiry > 0 && s.quantity_status === 'confirmed' && s.verification_status === 'verified')
    usable.sort((a, b) => a.days_to_expiry - b.days_to_expiry)
    if (!stock.length || stock.every((s) => s.tracking_mode === 'container')) {
      return { text: `「${m.name}」按容器（单瓶余量）管理，请在「容器」页操作或告诉我容器编号。`, tools }
    }
    if (!usable.length) return { text: `「${m.name}」当前没有可用批次（可能过期或未核验）。`, tools }
    tools.push({ name: 'get_stock', args: { material_id: m.id }, ok: true, result: { usable: usable.length } })
    const target = usable[0]
    return {
      text: `推荐批次：${target.batch_no}（FEFO：${target.days_to_expiry} 天后到期，库存 ${target.quantity} 瓶）。\n\n确认领用 1 瓶吗？回复「确认」即可执行出库。`,
      tools,
      confirm: { action: 'stock_out', batch_id: target.batch_id, quantity: 1, material_name: m.name, batch_no: target.batch_no }
    }
  }

  // 8) 设备
  if (/设备|校准|检定装置/.test(t)) {
    const devices = await api.devices({})
    tools.push({ name: 'get_device_status', args: {}, ok: true, result: { count: devices.length } })
    const today = new Date().toISOString().slice(0, 10)
    const lines = devices.map((d) => {
      const expired = d.next_verification_date && d.next_verification_date < today
      const unknown = !d.next_verification_date
      return `· ${d.name}：${unknown ? '⚠️ 校准日期待补录' : expired ? '❌ 校准已过期（' + d.next_verification_date + '）' : '✅ 有效至 ' + d.next_verification_date}`
    })
    return { text: '设备校准状态：\n' + lines.join('\n'), tools }
  }

  // 2) 批次/效期查询（兜底：更特异的意图已在上面返回）
  if (codeMatch || /批次|效期|有效期/.test(t)) {
    const all = await api.materials({})
    const m = pickMaterial(all, t)
    if (m) {
      tools.push({ name: 'search_materials', args: { keyword: m.code || m.name }, ok: true, result: { count: 1 } })
      const bs = await api.batches({ material_id: m.id })
      const lines = bs.map(
        (b) => `· 批次 ${b.batch_no}：有效期至 ${b.expiry_date || '待补录'}${b.expiry_date ? (b.expiry_date < new Date().toISOString().slice(0, 10) ? '（已过期 ❌）' : '') : '（不可领用）'}`
      )
      return { text: `「${m.name}」（${m.code}）共 ${bs.length} 个批次：\n` + lines.join('\n'), tools }
    }
  }

  return {
    text: '我可以查询：库存、批次效期、任务可行性、采购建议、预警、设备状态、追溯记录，\n也可以帮你发起领用（会先向你确认）。换个问法试试？',
    tools
  }
}

const pendingConfirm = ref(null)

async function send(text) {
  const t = (text || input.value).trim()
  if (!t || sending.value) return
  input.value = ''
  pushMsg('user', t)

  // 确认领用
  if (pendingConfirm.value && /确认|确定|是的|执行|好/.test(t)) {
    const c = pendingConfirm.value
    pendingConfirm.value = null
    sending.value = true
    try {
      const res = await api.stockOut({
        batch_id: c.batch_id,
        quantity: c.quantity,
        purpose: 'AI 助手领用',
        task: null,
        handled_by: currentUser()?.real_name || 'AI 助手',
        request_id: crypto.randomUUID?.() || 'rid-' + Date.now()
      })
      pushMsg('assistant', `✅ 已出库：${c.material_name} 批次 ${c.batch_no}，领用 ${c.quantity} 瓶${res?.quantity_after !== undefined ? '，剩余 ' + res.quantity_after + ' 瓶' : ''}。\n（幂等键已记录，重试不会重复扣减）`, {
        tools: [{ name: 'stock_out', args: { batch_id: c.batch_id, quantity: c.quantity }, ok: true, result: res }]
      })
    } catch (e) {
      pushMsg('assistant', `❌ 出库失败：${e?.response?.data?.detail || e.message || '未知错误'}`, { error: true })
    } finally {
      sending.value = false
    }
    return
  }
  if (pendingConfirm.value && /不|取消|算了/.test(t)) {
    const c = pendingConfirm.value
    pendingConfirm.value = null
    pushMsg('assistant', `已取消领用 ${c.material_name} 批次 ${c.batch_no}。`)
    return
  }

  sending.value = true
  const thinking = pushMsg('assistant', '')

  try {
    let reply = null
    if (!isMock()) {
      reply = await callAgent(t)
    }
    if (!reply) {
      reply = await localAnswer(t)
    }
    // 兼容 OpenAI 风格返回
    const out = typeof reply === 'string' ? { text: reply } : reply
    const textOut = out.text || out.content || out.message || '（Agent 无响应）'
    const msg = messages.value.find((m) => m.id === thinking.id)
    if (msg) {
      msg.text = textOut
      if (out.tools?.length || out.tool_calls?.length) {
        msg.tools = (out.tools || out.tool_calls || []).map((x) => ({
          name: x.name || x.function?.name || 'tool',
          args: typeof x.args === 'string' ? x.args : JSON.stringify(x.args || x.arguments || {}),
          ok: x.ok !== false,
          result: x.result ?? null
        }))
      }
      if (out.confirm) {
        msg.confirm = out.confirm
        pendingConfirm.value = out.confirm
      }
    }
    nextTick(() => bodyRef.value?.scrollTo({ top: bodyRef.value.scrollHeight, behavior: 'smooth' }))
  } catch (e) {
    const msg = messages.value.find((m) => m.id === thinking.id)
    if (msg) msg.text = '查询失败：' + (e.message || '未知错误')
  } finally {
    sending.value = false
  }
}

onMounted(() => {
  pushMsg(
    'assistant',
    '你好，我是标准物质管理助手。\n\n我能帮你查库存与效期、核查检定任务能否开展、给出采购建议、\n追踪物质的全生命周期记录，也可以代你发起领用（出库前我会先和你确认）。\n\n试试下面的快捷问题，或直接输入你的问题。'
  )
})
</script>

<template>
  <div>
    <div class="notice info">
      <el-icon><InfoFilled /></el-icon>
      <div>
        智能助手：通过自然语言查询与操作库存。Agent 服务在线时走
        Function Calling（工具清单与后端接口一一对应）；脱机演示时用同一套数据本地回答，效果一致。
        写操作前必须向你确认，且带幂等键，不会重复扣减。
      </div>
    </div>

    <div class="card chat">
      <div class="chat-body" ref="bodyRef">
        <div v-for="m in messages" :key="m.id" class="msg" :class="m.role">
          <div class="msg-avatar">
            <el-icon v-if="m.role === 'assistant'"><ChatDotRound /></el-icon>
            <el-icon v-else><User /></el-icon>
          </div>
          <div>
            <div class="msg-bubble">
              <template v-if="m.text">{{ m.text }}</template>
              <span v-else class="muted">
                <el-icon class="is-loading"><Loading /></el-icon>
                正在查询库存数据…
              </span>
            </div>
            <div v-if="toolsOf(m).length" class="msg-tools">
              <el-tooltip v-for="(tl, i) in toolsOf(m)" :key="i" :content="tl.result ? JSON.stringify(tl.result).slice(0, 120) : '调用成功'">
                <el-tag size="small" :type="tl.ok ? 'success' : 'danger'" effect="plain">
                  <el-icon style="margin-right: 2px"><SetUp /></el-icon>{{ tl.name }}
                </el-tag>
              </el-tooltip>
            </div>
          </div>
        </div>
      </div>

      <div class="quick-q">
        <el-button v-for="q in QUICK" :key="q.label" size="small" round @click="send(q.text)">{{ q.label }}</el-button>
      </div>

      <div class="chat-input">
        <el-input
          v-model="input"
          placeholder="例如：气相色谱仪检定明天能做吗？"
          :disabled="sending"
          @keyup.enter="send()"
        />
        <el-button type="primary" :loading="sending" @click="send()">发送</el-button>
      </div>
    </div>
  </div>
</template>
