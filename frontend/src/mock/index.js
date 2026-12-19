// 脱机 mock：接口签名与 http.js 完全一致，返回结构对齐后端 openapi
// 仅在后端未启动时启用，保证演示不翻车
import * as D from './data'
import { VERIFY_USABLE } from '../utils/dict'
import { diffDays, offsetDays, today } from '../utils/format'

const clone = (v) => JSON.parse(JSON.stringify(v))

// 简易本地状态（写操作会改这里）
const state = clone({
  materials: D.materials,
  batches: D.batches,
  stocks: D.stocks,
  containers: D.containers,
  devices: D.devices,
  projects: D.projects,
  projectMaterials: D.projectMaterials,
  projectDevices: D.projectDevices,
  certificates: D.certificates,
  batchValues: D.batchValues,
  stockLogs: D.stockLogs,
  auditLogs: D.auditLogs,
  users: D.users,
  alertEvents: D.alertEvents,
  inTransit: D.inTransit
})

let seq = 1000
const nextId = () => ++seq
const now = () => today() + ' ' + new Date().toTimeString().slice(0, 8)

/** 幂等键存储：request_id → { key指纹, result }（对齐后端 idempotency 行为） */
const idemStore = new Map()

/**
 * 幂等检查：命中时返回已存结果（duplicate:true，不重复执行）
 * 同键不同参数 → 409；同键同参数 → 重复返回原结果
 */
function idemCheck(requestId, data) {
  if (!requestId) return { miss: true }
  const fingerprint = JSON.stringify({ batch_id: data.batch_id, container_id: data.container_id ?? null, quantity: Number(data.quantity), counted_quantity: data.counted_quantity !== undefined ? Number(data.counted_quantity) : undefined, new_quantity: data.new_quantity !== undefined ? Number(data.new_quantity) : undefined })
  const hit = idemStore.get(String(requestId))
  if (hit) {
    if (hit.fingerprint !== fingerprint) {
      fail(409, '该 request_id 已用于不同参数，请核对后用新请求号重试')
    }
    return { hit: true, result: hit.result }
  }
  return { miss: true, fingerprint }
}

/** 写操作成功后登记幂等键 */
function idemRegister(requestId, fingerprint, result) {
  if (!requestId) return
  if (idemStore.size > 500) idemStore.clear() // 防泄漏
  idemStore.set(String(requestId), { fingerprint, result: clone(result) })
}

function materialById(id) {
  return state.materials.find((m) => m.id === Number(id))
}
function batchById(id) {
  return state.batches.find((b) => b.id === Number(id))
}
function stockByBatch(batchId) {
  return state.stocks.find((s) => s.batch_id === Number(batchId))
}

/** 重新计算库存行的派生字段（天数随日期变化） */
function refreshStock(s) {
  const b = batchById(s.batch_id)
  if (b) {
    s.expiry_date = b.expiry_date
    s.days_to_expiry = b.expiry_date ? diffDays(today(), b.expiry_date) : null
    s.verification_status = b.verification_status
    s.batch_status = b.status
  }
  const m = materialById(s.material_id)
  if (m) {
    s.material_code = m.code
    s.material_name = m.name
    s.material_status = m.status
  }
  return s
}

function audit(action, targetType, targetId, before, after, reason, user = 'admin') {
  state.auditLogs.unshift({
    id: nextId(),
    user_id: 1,
    username_snapshot: user,
    action,
    target_type: targetType,
    target_id: targetId,
    reason: reason || null,
    request_id: 'mock-' + nextId(),
    source: 'web',
    created_at: now(),
    before_data: before ? JSON.stringify(before) : null,
    after_data: after ? JSON.stringify(after) : null
  })
}

function stockLog(row, changeType, qty, unit, before, after, extra = {}) {
  state.stockLogs.unshift({
    id: nextId(),
    batch_id: row.batch_id,
    container_id: extra.container_id ?? null,
    change_type: changeType,
    change_type_name: { 1: '入库', 2: '领用·使用', 3: '报废', 4: '调整', 5: '盘点', 6: '开瓶' }[changeType],
    quantity: String(qty),
    quantity_unit: unit,
    before_quantity: String(before),
    after_quantity: String(after),
    operator: extra.operator || 'admin',
    handled_by: extra.handled_by || null,
    purpose: extra.purpose || null,
    reason: extra.reason || null,
    task: extra.task || null,
    data_source: 'demo',
    created_at: now(),
    material_name: row.material_name,
    batch_no: row.batch_no
  })
}

function fail(status, detail) {
  const e = new Error(detail)
  e.response = { status, data: { detail } }
  throw e
}

// ---------- 批次可用性（镜像后端 _batch_brief） ----------
function batchBrief(b, s, on) {
  const reasons = []
  let expired = false
  if (b.status !== 1) reasons.push('批次已停用')
  if (!VERIFY_USABLE.includes(b.verification_status)) {
    reasons.push(b.verification_status === 'machine_extracted' ? '机器提取，未完成核验' : '批次未完成核验')
  }
  if (b.expiry_date) {
    if (b.expiry_date < on) {
      expired = true
      reasons.push(`已于 ${b.expiry_date} 过期`)
    }
  } else {
    reasons.push('有效期待补录')
  }
  if (s && s.quantity_status === 'pending_count') reasons.push('库存待盘点')
  const quantity = s ? s.quantity : 0
  const usable = !reasons.length && quantity > 0
  if (!usable && quantity <= 0 && !reasons.length) reasons.push('库存为 0')
  return {
    batch_id: b.id,
    batch_no: b.batch_no,
    expiry_date: b.expiry_date,
    days_to_expiry: b.expiry_date ? diffDays(on, b.expiry_date) : null,
    expired,
    usable,
    unusable_reasons: reasons,
    quantity,
    quantity_status: s ? s.quantity_status : null,
    verification_status: b.verification_status,
    location: s ? s.location : null
  }
}

function containerBrief(c, batchUsable, on) {
  const reasons = []
  if (!batchUsable) reasons.push('所属批次不可用')
  if (![1, 2].includes(c.status)) reasons.push('容器状态不可领用')
  const eff = c.effective_expiry_date
  if (eff && eff < on) reasons.push(`容器已于 ${eff} 过期`)
  if (c.quantity_status === 'pending_count') reasons.push('容器余量待盘点')
  if (Number(c.remaining_quantity) <= 0) reasons.push('余量为 0')
  return {
    container_id: c.id,
    container_code: c.container_code,
    remaining_quantity: c.remaining_quantity,
    quantity_unit: c.quantity_unit,
    status: c.status,
    status_name: c.status_name,
    opened: c.status === 2,
    opened_expiry_date: c.opened_expiry_date,
    effective_expiry_date: eff,
    usable: !reasons.length,
    unusable_reasons: reasons,
    location: c.location
  }
}

/** 物质维度任务简报（镜像后端 build_material_brief） */
function materialBrief(m, on, taskQuantity, projectId = null) {
  // 必须限定在当前项目下的关联（同一物质可被多个项目引用，用量不同）
  const link = projectId
    ? state.projectMaterials.find((p) => p.project_id === projectId && p.material_id === m.id)
    : state.projectMaterials.find((p) => p.material_id === m.id)
  const expected = link?.expected_usage ?? null
  const unit = link?.usage_unit ?? null

  const briefs = []
  const usableBatches = []
  for (const b of state.batches.filter((x) => x.material_id === m.id)) {
    const s = stockByBatch(b.id)
    const bb = batchBrief(b, s, on)
    const cbs = state.containers
      .filter((c) => c.batch_id === b.id)
      .map((c) => containerBrief(c, bb.usable, on))
    // 容器模式下，批次可用取决于是否有可用容器
    if (state.containers.some((c) => c.batch_id === b.id)) {
      const uc = cbs.filter((c) => c.usable)
      bb.usable = uc.length > 0
      if (!uc.length) {
        const seen = new Set(bb.unusable_reasons)
        for (const cb of cbs) for (const r of cb.unusable_reasons) if (!seen.has(r)) { bb.unusable_reasons.push(r); seen.add(r) }
      }
    }
    briefs.push(bb)
    if (bb.usable) usableBatches.push({ b, bb, cbs })
  }

  const requiredQuantity = expected !== null ? Number(expected) * taskQuantity : null
  const allContainers = usableBatches.flatMap((x) => x.cbs)

  // 可用数量：按单位分组，不同单位不混加
  let available = null
  let availUnit = unit
  let availNote = null
  if (usableBatches.length) {
    if (allContainers.length) {
      const usableC = allContainers.filter((c) => c.usable)
      if (usableC.length) {
        availUnit = usableC[0].quantity_unit
        available = usableC.reduce((a, c) => a + Number(c.remaining_quantity), 0)
      }
    } else {
      available = usableBatches.reduce((a, x) => a + x.bb.quantity, 0)
      availUnit = '瓶'
    }
  }
  if (unit && availUnit && unit !== availUnit) {
    availNote = `需求单位 ${unit} 与库存单位 ${availUnit} 不一致，不能直接比较`
  }

  let status
  if (m.status !== 1) status = 'material_disabled'
  else if (!VERIFY_USABLE.includes(m.verification_status)) status = 'pending_verification'
  else if (!usableBatches.length) {
    const allExpired = briefs.length > 0 && briefs.every((x) => x.expired)
    const allPending = briefs.length > 0 && briefs.every((x) => x.quantity_status === 'pending_count')
    if (allExpired) status = 'all_expired'
    else if (allPending) status = 'pending_count'
    else status = 'no_usable_batch'
  } else if (expected === null) status = 'usage_not_configured'
  else if (availNote) status = 'unit_mismatch'
  else if (available !== null && requiredQuantity !== null && available < requiredQuantity) status = 'insufficient_stock'
  else status = 'sufficient'

  // FEFO 推荐：近效期优先
  let recommendedBatchId = null
  let recommendedContainerId = null
  let recommendReason = null
  let allocationPlan = []
  if (usableBatches.length) {
    const sorted = [...usableBatches].sort((x, y) => {
      const ex = x.cbs.filter((c) => c.usable).map((c) => c.effective_expiry_date).filter(Boolean)
      const ey = y.cbs.filter((c) => c.usable).map((c) => c.effective_expiry_date).filter(Boolean)
      const dx = ex.length ? ex.sort()[0] : x.bb.expiry_date || '9999-12-31'
      const dy = ey.length ? ey.sort()[0] : y.bb.expiry_date || '9999-12-31'
      return dx < dy ? -1 : dx > dy ? 1 : 0
    })
    const rec = sorted[0]
    recommendedBatchId = rec.b.id
    const usableC = rec.cbs.filter((c) => c.usable).sort((a, b) => (a.effective_expiry_date || '9999') < (b.effective_expiry_date || '9999') ? -1 : 1)
    if (usableC.length) recommendedContainerId = usableC[0].container_id
    recommendReason = `先到期先出（FEFO）：批次 ${rec.b.batch_no} 有效期 ${rec.bb.expiry_date || '待补录'}，在可用批次中最早`

    // 分配方案：多批次/多容器合计满足
    if (requiredQuantity !== null && requiredQuantity > 0) {
      let need = requiredQuantity
      const pool = []
      for (const item of sorted) {
        const uc = item.cbs.filter((c) => c.usable)
        if (uc.length) {
          for (const c of uc) pool.push({ container_id: c.container_id, batch_id: item.b.id, qty: Number(c.remaining_quantity), unit: c.quantity_unit, note: `容器 ${c.container_code}` })
        } else {
          pool.push({ container_id: null, batch_id: item.b.id, qty: item.bb.quantity, unit: '瓶', note: `批次 ${item.b.batch_no}` })
        }
      }
      for (const p of pool) {
        if (need <= 0) break
        const take = Math.min(need, p.qty)
        if (take > 0) {
          allocationPlan.push({ container_id: p.container_id, batch_id: p.batch_id, quantity: String(take), quantity_unit: p.unit, note: p.note })
          need -= take
        }
      }
    }
  }

  const sufficient = status === 'sufficient'
  return {
    material_id: m.id,
    material_code: m.code,
    material_name: m.name,
    usage_note: link?.basis ?? null,
    requirement_type: link?.requirement_type ?? 'required',
    expected_usage: expected,
    usage_unit: unit,
    concentration_requirement: link?.concentration_requirement ?? null,
    concentration_status: link?.concentration_requirement ? 'satisfied' : 'not_configured',
    concentration_note: link?.concentration_requirement ? '与批次定值一致' : '项目关联未配置浓度要求',
    material_status: m.status,
    verification_status: m.verification_status,
    batches: briefs,
    containers: allContainers,
    usable_stock: available === null ? '0' : String(available),
    sufficient,
    status,
    required_quantity: requiredQuantity === null ? null : String(requiredQuantity),
    available_quantity: available === null ? null : String(available),
    allocation_plan: allocationPlan,
    recommended_batch_id: recommendedBatchId,
    recommended_container_id: recommendedContainerId,
    recommend_reason: recommendReason,
    shortage: usableBatches.length === 0
  }
}

/** 项目任务一查（镜像后端 ProjectTaskBrief） */
function projectTaskBrief(projectId, plannedDate, taskQuantity) {
  const p = state.projects.find((x) => x.id === Number(projectId))
  if (!p) fail(404, '检定项目不存在')
  const on = plannedDate || today()
  const links = state.projectMaterials.filter((x) => x.project_id === p.id)
  const materials = links
    .map((l) => materialBrief(materialById(l.material_id), on, taskQuantity, p.id))
    .filter(Boolean)

  const deviceLinks = state.projectDevices.filter((x) => x.project_id === p.id)
  const devices = deviceLinks.map((l) => {
    const d = state.devices.find((x) => x.id === l.device_id)
    if (!d) return null
    let calibration = 'unknown'
    let note = '校准日期待补录'
    if (d.next_verification_date) {
      calibration = d.next_verification_date < on ? 'expired' : 'valid'
      note = calibration === 'expired' ? `校准/检定已于 ${d.next_verification_date} 过期` : `校准有效期至 ${d.next_verification_date}`
    }
    const certOk = !d.cert_valid_to || d.cert_valid_to >= on
    const certNote = d.cert_valid_to
      ? certOk ? `考核证书有效至 ${d.cert_valid_to}` : `考核证书已于 ${d.cert_valid_to} 过期`
      : '考核证书待补录'
    return {
      id: d.id,
      name: d.name,
      device_type: d.device_type,
      location: d.location,
      manager: d.manager,
      calibration_status: calibration,
      calibration_note: note,
      device_cert_ok: certOk,
      device_cert_note: certNote,
      assessment_cert_days: d.cert_valid_to ? diffDays(on, d.cert_valid_to) : null,
      next_verification_date: d.next_verification_date,
      cert_valid_to: d.cert_valid_to
    }
  }).filter(Boolean)

  const blockReasons = []
  const readyReasons = []
  const missing = []

  for (const mb of materials) {
    if (mb.requirement_type !== 'required') continue
    if (mb.status === 'sufficient') {
      readyReasons.push(`${mb.material_name}：库存充足`)
    } else if (mb.status === 'usage_not_configured') {
      blockReasons.push(`${mb.material_name}：项目关联未填预计用量，无法判断数量是否满足`)
    } else if (mb.status === 'unit_mismatch') {
      blockReasons.push(`${mb.material_name}：需求单位与库存单位不一致`)
    } else if (mb.status === 'insufficient_stock') {
      blockReasons.push(`${mb.material_name}：库存不足，需要 ${mb.required_quantity} ${mb.usage_unit}，可用 ${mb.available_quantity}`)
    } else if (mb.status === 'all_expired') {
      blockReasons.push(`${mb.material_name}：全部批次已过期`)
    } else if (mb.status === 'pending_count') {
      blockReasons.push(`${mb.material_name}：库存待盘点，数量未知`)
    } else if (mb.status === 'pending_verification') {
      blockReasons.push(`${mb.material_name}：档案待核验`)
    } else if (mb.status === 'material_disabled') {
      blockReasons.push(`${mb.material_name}：物质已停用`)
    } else {
      blockReasons.push(`${mb.material_name}：无可用批次`)
      missing.push(mb.material_name)
    }
  }

  for (const d of devices) {
    if (d.calibration_status === 'expired') blockReasons.push(`设备「${d.name}」校准/检定已过期（${d.next_verification_date}）`)
    else if (d.calibration_status === 'unknown') blockReasons.push(`设备「${d.name}」校准日期待补录`)
    else readyReasons.push(`设备「${d.name}」校准有效`)
    if (!d.device_cert_ok) blockReasons.push(`设备「${d.name}」考核证书已过期`)
  }

  const taskReady = blockReasons.length === 0
  const summary = taskReady
    ? `任务可以开展：${readyReasons.join('；')}`
    : `任务暂不可开展：${blockReasons.join('；')}`

  return {
    project: p,
    planned_date: on,
    task_quantity: taskQuantity,
    materials,
    devices,
    missing_required: missing,
    task_ready: taskReady,
    ready_reasons: readyReasons,
    block_reasons: blockReasons,
    summary
  }
}

/** 采购建议（镜像后端 purchase.py 的算法口径） */
function purchaseSuggestions(params = {}) {
  const windowDays = params.window_days ?? 180
  const leadDays = params.lead_days ?? 90
  const safetyDays = params.safety_days ?? 30
  const rows = []

  for (const m of state.materials) {
    if (params.material_id && Number(params.material_id) !== m.id) continue
    const mStocks = state.stocks.filter((s) => s.material_id === m.id)
    const usable = mStocks.filter(
      (s) => s.quantity_status === 'confirmed' &&
        s.verification_status && VERIFY_USABLE.includes(s.verification_status) &&
        s.days_to_expiry !== null && s.days_to_expiry >= 0
    )
    const pending = mStocks.some((s) => s.quantity_status === 'pending_count')
    const usableStock = usable.reduce((a, s) => a + s.quantity, 0)

    // 统计窗口内消耗
    const used = state.stockLogs
      .filter((l) => l.change_type === 2 && mStocks.some((s) => s.batch_id === l.batch_id))
      .reduce((a, l) => a + Number(l.quantity || 0), 0)
    const actualDays = Math.min(windowDays, 180)
    const dailyAvg = used / actualDays

    const inTransitQty = state.inTransit
      .filter((t) => t.material_id === m.id && t.status === 'in_transit')
      .reduce((a, t) => a + Number(t.quantity || 0), 0)

    let dataStatus = 'ok'
    let reason = ''
    if (pending && usableStock === 0) {
      dataStatus = 'unknown_stock'
      reason = '库存待盘点，实际数量未知，无法给出采购量；请先盘点确认'
    } else if (used === 0) {
      dataStatus = 'insufficient_history'
      reason = '统计窗口内无领用记录，无法测算日均消耗'
    }

    const needed = dailyAvg * leadDays
    const safety = dailyAvg * safetyDays
    const expiringSoon = usable.filter((s) => s.days_to_expiry <= 30).reduce((a, s) => a + s.quantity, 0)
    const consumableCover = Math.max(0, usableStock - expiringSoon)
    let suggested = 0
    if (dataStatus === 'ok') {
      suggested = Math.max(0, Math.ceil(needed + safety - consumableCover - inTransitQty))
    }

    let risk = 'none'
    if (dataStatus === 'ok') {
      if (usableStock === 0) risk = 'high'
      else if (suggested > 0) risk = 'medium'
      else risk = 'low'
    }

    if (dataStatus === 'ok') {
      reason = `日均消耗 ${dailyAvg.toFixed(4)} 瓶/天 × 提前期 ${leadDays} 天 = 预计需求 ${needed.toFixed(2)}；` +
        `加安全库存 ${safety.toFixed(2)}（${safetyDays} 天）；` +
        `减可消耗有效库存 ${consumableCover}（总可用 ${usableStock}，其中临期 ${expiringSoon}）；` +
        `减在途 ${inTransitQty}；按包装规格向上取整 → 建议 ${suggested} 瓶`
    }

    rows.push({
      material_id: m.id,
      material_code: m.code,
      material_name: m.name,
      data_status: dataStatus,
      used_in_window: String(used),
      window_days: windowDays,
      actual_days: actualDays,
      daily_avg: dailyAvg.toFixed(6),
      lead_days: leadDays,
      safety_days: safetyDays,
      needed_qty: needed.toFixed(4),
      safety_qty: safety.toFixed(4),
      usable_stock: String(usableStock),
      expiring_soon_qty: String(expiringSoon),
      consumable_cover: String(consumableCover),
      in_transit: String(inTransitQty),
      suggested_qty: String(suggested),
      suggested_date: suggested > 0 ? offsetDays(Math.max(0, Math.floor(consumableCover / Math.max(dailyAvg, 0.0001)) - leadDays)) : null,
      risk_level: risk,
      shortage: usableStock === 0,
      reason
    })
  }
  return rows
}

function statsOverview() {
  const on = today()
  let effective = 0
  let expired = 0
  let pending = 0
  let unverified = 0
  for (const s of state.stocks) {
    const b = batchById(s.batch_id)
    const m = materialById(s.material_id)
    if (b?.expiry_date && b.expiry_date < on && b.status === 1) expired++
    if (s.quantity_status === 'pending_count') pending++
    if (b && m && b.status === 1 && m.status === 1 && b.expiry_date && b.expiry_date >= on && s.quantity_status === 'confirmed') {
      effective += s.quantity
    }
  }
  for (const m of state.materials) {
    if (!VERIFY_USABLE.includes(m.verification_status)) unverified++
  }
  return {
    materials: state.materials.length,
    batches: state.batches.length,
    certificates: state.certificates.length,
    containers: state.containers.length,
    devices: state.devices.length,
    projects: state.projects.length,
    users: state.users.length,
    effective_stock_bottles: effective,
    expired_batches: expired,
    pending_count: pending,
    unverified_materials: unverified,
    open_alerts: state.alertEvents.filter((a) => a.status === 'open').length,
    as_of: on
  }
}

function expiryAlerts(days = 90) {
  return state.stocks
    .filter((s) => s.days_to_expiry !== null && s.days_to_expiry <= days)
    .map((s) => ({
      batch_id: s.batch_id,
      material_code: s.material_code,
      material_name: s.material_name,
      batch_no: s.batch_no,
      expiry_date: s.expiry_date,
      days_to_expiry: s.days_to_expiry,
      quantity: s.quantity,
      location: s.location,
      verification_status: s.verification_status,
      quantity_status: s.quantity_status
    }))
    .sort((a, b) => a.days_to_expiry - b.days_to_expiry)
}

function stockAlerts() {
  return state.stocks
    .filter((s) => s.quantity_status === 'confirmed' && s.min_quantity !== null && s.quantity <= Number(s.min_quantity))
    .map((s) => ({
      stock_id: s.stock_id,
      batch_id: s.batch_id,
      batch_no: s.batch_no,
      material_code: s.material_code,
      material_name: s.material_name,
      quantity: s.quantity,
      min_quantity: s.min_quantity,
      location: s.location,
      quantity_status: s.quantity_status
    }))
}

function deviceCertAlerts() {
  return state.devices
    .filter((d) => d.cert_valid_to && diffDays(today(), d.cert_valid_to) <= 90)
    .map((d) => ({
      device_id: d.id,
      device_name: d.name,
      cert_no: d.cert_no,
      cert_valid_to: d.cert_valid_to,
      days_to_expiry: diffDays(today(), d.cert_valid_to),
      next_verification_date: d.next_verification_date,
      manager: d.manager
    }))
}

function alertsSummary() {
  const open = state.alertEvents.filter((a) => a.status === 'open')
  const byType = {}
  const bySeverity = {}
  for (const a of open) {
    byType[a.alert_type] = (byType[a.alert_type] || 0) + 1
    bySeverity[a.severity] = (bySeverity[a.severity] || 0) + 1
  }
  return {
    open_count: open.length,
    by_type: byType,
    by_severity: bySeverity,
    last_run: null,
    config: { expiry_days: [7, 30, 60, 90], low_stock_enabled: true }
  }
}

function alertsOverview() {
  const open = state.alertEvents.filter((a) => a.status === 'open')
  return {
    summary: alertsSummary(),
    top_critical: open.filter((a) => a.severity === 'critical').slice(0, 10),
    top_warnings: open.filter((a) => a.severity === 'warning').slice(0, 20),
    suggestion: '优先处理 critical（已过期/证书过期），再按有效期先后处理临期预警；待盘点项请尽快盘点确认'
  }
}

function dataQualitySummary() {
  const counts = { P0: 0, P1: 0, P2: 0, INFO: 0 }
  for (const i of D.qualityIssues) counts[i.level] = (counts[i.level] || 0) + 1
  return { ...counts, total: D.qualityIssues.length, as_of: today() }
}

// ---------- 与 http.js 同名的接口 ----------
export const api = {
  health: async () => ({ status: 'ok', database: 'ok', mode: 'mock' }),
  login: async (username, password) => {
    const u = D.demoAccounts.find((a) => a.username === username && a.password === password)
    if (!u) fail(401, '用户名或密码错误')
    return { token: 'mock-token-' + username, user_id: u.username === 'admin' ? 1 : u.username === 'xiaowang' ? 2 : 3, username: u.username, role: u.role, role_name: u.role_name, real_name: u.real_name }
  },
  me: async () => ({ user_id: 1, username: 'admin', role: 1, role_name: '管理员' }),

  statsOverview: async () => statsOverview(),
  statsConsumption: async () => clone(D.consumption),
  statsByProject: async () => clone(D.byProject),
  statsByOperator: async () => clone(D.byOperator),
  statsByBatch: async () => clone(state.stocks).map((s) => ({ batch_id: s.batch_id, batch_no: s.batch_no, material_name: s.material_name, quantity: s.quantity, out_qty: String(state.stockLogs.filter((l) => l.batch_id === s.batch_id && l.change_type === 2).reduce((a, l) => a + Number(l.quantity || 0), 0)) })),

  materials: async (params = {}) => {
    let list = clone(state.materials)
    if (params.keyword) {
      const k = String(params.keyword).toLowerCase()
      list = list.filter((m) => [m.code, m.name, m.name_en, m.cas_no].some((x) => (x || '').toLowerCase().includes(k)))
    }
    if (params.status) list = list.filter((m) => m.status === Number(params.status))
    return list
  },
  material: async (id) => {
    const m = materialById(id)
    if (!m) fail(404, '标准物质不存在')
    return clone(m)
  },
  createMaterial: async (data) => {
    const m = { id: nextId(), status: 1, created_at: now(), updated_at: now(), ...data }
    state.materials.push(m)
    audit('material_create', 'material', m.id, null, { code: m.code })
    return clone(m)
  },
  updateMaterial: async (id, data) => {
    const m = materialById(id)
    if (!m) fail(404, '标准物质不存在')
    const before = { name: m.name, standard_value: m.standard_value }
    Object.assign(m, data, { updated_at: now() })
    audit('material_update', 'material', m.id, before, data)
    return clone(m)
  },
  deleteMaterial: async (id) => {
    const m = materialById(id)
    if (!m) fail(404, '标准物质不存在')
    if (state.batches.some((b) => b.material_id === m.id)) fail(409, '该物质已有批次，不能删除')
    state.materials = state.materials.filter((x) => x.id !== m.id)
    audit('material_delete', 'material', m.id, { code: m.code }, null)
    return { ok: true }
  },
  disableMaterial: async (id) => {
    const m = materialById(id)
    if (!m) fail(404, '标准物质不存在')
    m.status = 2
    audit('material_disable', 'material', m.id, { status: 1 }, { status: 2 })
    return clone(m)
  },
  enableMaterial: async (id) => {
    const m = materialById(id)
    if (!m) fail(404, '标准物质不存在')
    m.status = 1
    audit('material_enable', 'material', m.id, { status: 2 }, { status: 1 })
    return clone(m)
  },
  materialComponents: async (id) => {
    const c = D.materialComponents[id]
    if (c) return clone(c)
    const m = materialById(id)
    return { material_id: Number(id), material_code: m?.code, material_name: m?.name, note: '该物质为单一组分', current: [], history: [] }
  },
  materialTrace: async (id) => {
    const m = materialById(id)
    if (!m) fail(404, '标准物质不存在')
    const bs = state.batches.filter((b) => b.material_id === m.id)
    return {
      material: clone(m),
      batches: clone(bs),
      certificates: clone(state.certificates.filter((c) => bs.some((b) => b.id === c.batch_id))),
      stock_logs: clone(state.stockLogs.filter((l) => bs.some((b) => b.id === l.batch_id))),
      containers: clone(state.containers.filter((c) => bs.some((b) => b.id === c.batch_id))),
      projects: clone(state.projects.filter((p) => state.projectMaterials.some((pm) => pm.project_id === p.id && pm.material_id === m.id))),
      audit: clone(state.auditLogs.filter((a) => a.target_type === 'material' && a.target_id === m.id))
    }
  },
  materialTraceability: async (id) => {
    const m = materialById(id)
    const bs = state.batches.filter((b) => b.material_id === m.id)
    return bs.flatMap((b) => state.batchValues.filter((v) => v.batch_id === b.id).map((v) => ({
      batch_id: b.id, batch_no: b.batch_no, component: v.component, standard_value: v.standard_value,
      value_unit: v.value_unit, uncertainty: v.uncertainty, coverage_factor: v.coverage_factor,
      source_type: 'certificate', source_page: 2, source_table: '表1', extraction_method: 'pdftotext',
      verified_by: 'admin', verification_status: 'source_checked'
    })))
  },

  batches: async (params = {}) => {
    let list = clone(state.batches)
    if (params.material_id) list = list.filter((b) => b.material_id === Number(params.material_id))
    if (params.keyword) {
      const k = String(params.keyword).toLowerCase()
      list = list.filter((b) => (b.batch_no || '').toLowerCase().includes(k))
    }
    return list.map((b) => {
      const m = materialById(b.material_id)
      return { ...b, material_code: m?.code ?? null, material_name: m?.name ?? null }
    })
  },
  batch: async (id) => {
    const b = batchById(id)
    if (!b) fail(404, '批次不存在')
    const m = materialById(b.material_id)
    return { ...clone(b), material_code: m?.code ?? null, material_name: m?.name ?? null }
  },
  createBatch: async (data) => {
    const b = { id: nextId(), status: 1, verification_status: 'pending', data_source: 'manual', ...data }
    state.batches.push(b)
    // 自动建待盘点库存卡
    const m = materialById(b.material_id)
    state.stocks.push(refreshStock({
      stock_id: nextId(), batch_id: b.id, batch_no: b.batch_no, material_id: b.material_id,
      material_code: m?.code, material_name: m?.name, quantity: 0, min_quantity: null,
      location: null, expiry_date: b.expiry_date, days_to_expiry: null, batch_status: 1,
      material_status: m?.status ?? 1, verification_status: b.verification_status,
      quantity_status: 'pending_count', tracking_mode: 'bottle'
    }))
    audit('batch_create', 'batch', b.id, null, { batch_no: b.batch_no })
    return clone(b)
  },
  updateBatch: async (id, data) => {
    const b = batchById(id)
    if (!b) fail(404, '批次不存在')
    Object.assign(b, data)
    const s = stockByBatch(b.id)
    if (s) refreshStock(s)
    audit('batch_update', 'batch', b.id, null, data)
    return clone(b)
  },
  deleteBatch: async (id) => {
    const b = batchById(id)
    if (!b) fail(404, '批次不存在')
    if (state.stockLogs.some((l) => l.batch_id === b.id)) fail(409, '该批次已有库存流水，不能删除')
    state.batches = state.batches.filter((x) => x.id !== b.id)
    state.stocks = state.stocks.filter((s) => s.batch_id !== b.id)
    audit('batch_delete', 'batch', b.id, { batch_no: b.batch_no }, null)
    return { ok: true }
  },
  disableBatch: async (id) => {
    const b = batchById(id)
    if (!b) fail(404, '批次不存在')
    b.status = 2
    const s = stockByBatch(b.id)
    if (s) refreshStock(s)
    audit('batch_disable', 'batch', b.id, { status: 1 }, { status: 2 })
    return clone(b)
  },
  enableBatch: async (id) => {
    const b = batchById(id)
    if (!b) fail(404, '批次不存在')
    b.status = 1
    const s = stockByBatch(b.id)
    if (s) refreshStock(s)
    audit('batch_enable', 'batch', b.id, { status: 2 }, { status: 1 })
    return clone(b)
  },
  batchValues: async (id) => clone(state.batchValues.filter((v) => v.batch_id === Number(id))),
  createBatchValue: async (id, data) => {
    const v = { id: nextId(), batch_id: Number(id), ...data }
    state.batchValues.push(v)
    audit('batch_value_create', 'batch', Number(id), null, data)
    return clone(v)
  },
  deleteBatchValue: async (batchId, valueId) => {
    state.batchValues = state.batchValues.filter((v) => v.id !== Number(valueId))
    audit('batch_value_delete', 'batch', Number(batchId), null, { value_id: valueId })
    return { ok: true }
  },
  batchTrace: async (id) => {
    const b = batchById(id)
    if (!b) fail(404, '批次不存在')
    return {
      batch: clone(b),
      material: clone(materialById(b.material_id)),
      certificates: clone(state.certificates.filter((c) => c.batch_id === b.id)),
      stock: clone(stockByBatch(b.id)),
      stock_logs: clone(state.stockLogs.filter((l) => l.batch_id === b.id)),
      containers: clone(state.containers.filter((c) => c.batch_id === b.id)),
      values: clone(state.batchValues.filter((v) => v.batch_id === b.id))
    }
  },
  batchTraceability: async (id) => {
    const b = batchById(id)
    return state.batchValues.filter((v) => v.batch_id === Number(id)).map((v) => ({
      batch_id: b.id, batch_no: b.batch_no, component: v.component, standard_value: v.standard_value,
      value_unit: v.value_unit, uncertainty: v.uncertainty, coverage_factor: v.coverage_factor,
      source_type: 'certificate', source_page: 2, source_table: '表1', extraction_method: 'pdftotext',
      verified_by: 'admin', verification_status: 'source_checked'
    }))
  },

  stock: async (params = {}) => {
    let list = clone(state.stocks).map(refreshStock)
    if (params.keyword) {
      const k = String(params.keyword).toLowerCase()
      list = list.filter((s) => [s.batch_no, s.material_code, s.material_name, s.location].some((x) => (x || '').toLowerCase().includes(k)))
    }
    return list
  },
  stockLogs: async (params = {}) => {
    let list = clone(state.stockLogs)
    if (params.batch_id) list = list.filter((l) => l.batch_id === Number(params.batch_id))
    return list.slice(0, params.limit ?? 100)
  },
  stockIn: async (data) => {
    const idem = idemCheck(data.request_id, data)
    if (idem.hit) return { ...idem.result, duplicate: true }
    const s = stockByBatch(data.batch_id)
    if (!s) fail(404, '库存卡不存在')
    const b = batchById(data.batch_id)
    if (b.status !== 1) fail(400, '批次已停用，不能入库')
    if (b.expiry_date && b.expiry_date < today()) fail(400, `批次已于 ${b.expiry_date} 过期，不能入库`)
    if (s.tracking_mode === 'container') fail(409, '该批次为容器明细模式，请用容器登记')
    const before = s.quantity
    s.quantity += Number(data.quantity)
    s.quantity_status = 'confirmed'
    refreshStock(s)
    stockLog(s, 1, data.quantity, '瓶', before, s.quantity, { purpose: data.purpose, handled_by: data.handled_by })
    audit('stock_in', 'stock', s.stock_id, { quantity: before }, { quantity: s.quantity }, null, 'admin')
    const result = { ok: true, stock_id: s.stock_id, quantity_before: before, quantity_after: s.quantity, duplicate: false }
    idemRegister(data.request_id, idem.fingerprint, result)
    return result
  },
  stockOut: async (data) => {
    const idem = idemCheck(data.request_id, data)
    if (idem.hit) return { ...idem.result, duplicate: true }
    const s = stockByBatch(data.batch_id)
    if (!s) fail(404, '库存卡不存在')
    const b = batchById(data.batch_id)
    if (b.status !== 1) fail(400, '批次已停用，不能领用')
    if (b.expiry_date && b.expiry_date < today()) fail(400, `批次已于 ${b.expiry_date} 过期，禁止出库`)
    if (!VERIFY_USABLE.includes(b.verification_status)) fail(400, '批次未完成核验，不能领用')
    if (s.quantity_status === 'pending_count') fail(400, '库存待盘点，数量未知，不能领用')
    if (s.tracking_mode === 'container') fail(409, '该批次为容器明细模式，请用「实际用量扣减」')
    if (s.quantity < Number(data.quantity)) fail(400, `库存不足：当前 ${s.quantity} 瓶，需要 ${data.quantity} 瓶`)
    const before = s.quantity
    s.quantity -= Number(data.quantity)
    refreshStock(s)
    stockLog(s, 2, data.quantity, '瓶', before, s.quantity, { purpose: data.purpose, task: data.task, handled_by: data.handled_by })
    audit('stock_out', 'stock', s.stock_id, { quantity: before }, { quantity: s.quantity }, null, 'admin')
    const result = { ok: true, stock_id: s.stock_id, quantity_before: before, quantity_after: s.quantity, duplicate: false }
    idemRegister(data.request_id, idem.fingerprint, result)
    return result
  },
  stockConsume: async (data) => {
    const idem = idemCheck(data.request_id, data)
    if (idem.hit) return { ...idem.result, duplicate: true }
    if (data.container_id) {
      const c = state.containers.find((x) => x.id === Number(data.container_id))
      if (!c) fail(404, '容器不存在')
      const s = stockByBatch(c.batch_id)
      const before = Number(c.remaining_quantity)
      const take = Number(data.quantity)
      if (take <= 0) fail(400, '使用量必须大于 0')
      if (take > before) fail(400, `余量不足：当前 ${before}${c.quantity_unit}，需要 ${take}${c.quantity_unit}`)
      c.remaining_quantity = String(before - take)
      if (Number(c.remaining_quantity) === 0) { c.status = 3; c.status_name = '已耗尽' }
      stockLog(s, 2, take, c.quantity_unit, before, c.remaining_quantity, { container_id: c.id, purpose: data.purpose, task: data.task, handled_by: data.handled_by })
      audit('stock_consume', 'container', c.id, { remaining: before }, { remaining: c.remaining_quantity })
      const result = { ok: true, container_id: c.id, quantity_before: before, quantity_after: Number(c.remaining_quantity), duplicate: false }
      idemRegister(data.request_id, idem.fingerprint, result)
      return result
    }
    return api.stockOut({ batch_id: data.batch_id, quantity: Number(data.quantity), purpose: data.purpose, task: data.task, handled_by: data.handled_by })
  },
  stockCheck: async (data) => {
    const idem = idemCheck(data.request_id, data)
    if (idem.hit) return { ...idem.result, duplicate: true }
    if (data.container_id) {
      const c = state.containers.find((x) => x.id === Number(data.container_id))
      if (!c) fail(404, '容器不存在')
      const before = c.remaining_quantity
      c.remaining_quantity = String(data.counted_quantity)
      c.quantity_status = 'confirmed'
      const s = stockByBatch(c.batch_id)
      stockLog(s, 5, data.counted_quantity, c.quantity_unit, before, c.remaining_quantity, { container_id: c.id, reason: data.reason })
      audit('stock_check', 'container', c.id, { remaining: before }, { remaining: c.remaining_quantity }, data.reason)
      const result = { ok: true, container_id: c.id, quantity_before: before, quantity_after: Number(c.remaining_quantity), duplicate: false }
      idemRegister(data.request_id, idem.fingerprint, result)
      return result
    }
    const s = stockByBatch(data.batch_id)
    if (!s) fail(404, '库存卡不存在')
    const before = s.quantity
    s.quantity = Number(data.counted_quantity)
    s.quantity_status = 'confirmed'
    if (data.min_quantity !== undefined && data.min_quantity !== null) s.min_quantity = String(data.min_quantity)
    if (data.location) s.location = data.location
    refreshStock(s)
    stockLog(s, 5, data.counted_quantity, '瓶', before, s.quantity, { reason: data.reason })
    audit('stock_check', 'stock', s.stock_id, { quantity: before, quantity_status: 'pending_count' }, { quantity: s.quantity, quantity_status: 'confirmed' }, data.reason)
    const result = { ok: true, stock_id: s.stock_id, quantity_before: before, quantity_after: s.quantity, duplicate: false }
    idemRegister(data.request_id, idem.fingerprint, result)
    return result
  },
  stockScrap: async (data) => {
    const idem = idemCheck(data.request_id, data)
    if (idem.hit) return { ...idem.result, duplicate: true }
    if (!data.reason) fail(422, '报废原因必填')
    const s = stockByBatch(data.batch_id)
    if (!s) fail(404, '库存卡不存在')
    const qty = Number(data.quantity ?? s.quantity)
    if (s.quantity < qty) fail(400, `库存不足：当前 ${s.quantity} 瓶，报废 ${qty} 瓶`)
    const before = s.quantity
    s.quantity -= qty
    refreshStock(s)
    stockLog(s, 3, qty, '瓶', before, s.quantity, { reason: data.reason })
    audit('stock_scrap', 'stock', s.stock_id, { quantity: before }, { quantity: s.quantity }, data.reason)
    const result = { ok: true, stock_id: s.stock_id, quantity_before: before, quantity_after: s.quantity, duplicate: false }
    idemRegister(data.request_id, idem.fingerprint, result)
    return result
  },
  stockAdjust: async (data) => {
    const idem = idemCheck(data.request_id, data)
    if (idem.hit) return { ...idem.result, duplicate: true }
    if (!data.reason) fail(422, '调整原因必填')
    const s = stockByBatch(data.batch_id)
    if (!s) fail(404, '库存卡不存在')
    const before = s.quantity
    s.quantity = Number(data.new_quantity)
    s.quantity_status = 'confirmed'
    refreshStock(s)
    stockLog(s, 4, data.new_quantity, '瓶', before, s.quantity, { reason: data.reason })
    audit('stock_adjust', 'stock', s.stock_id, { quantity: before }, { quantity: s.quantity }, data.reason)
    const result = { ok: true, stock_id: s.stock_id, quantity_before: before, quantity_after: s.quantity, duplicate: false }
    idemRegister(data.request_id, idem.fingerprint, result)
    return result
  },
  stockThreshold: async (batchId, minQuantity) => {
    const s = stockByBatch(batchId)
    if (!s) fail(404, '库存卡不存在')
    s.min_quantity = String(minQuantity)
    audit('stock_threshold', 'stock', s.stock_id, null, { min_quantity: minQuantity })
    return { ok: true }
  },
  convertToContainers: async (data) => {
    const s = stockByBatch(data.batch_id)
    if (!s) fail(404, '库存卡不存在')
    if (!data.reason) fail(422, '迁移原因必填')
    s.tracking_mode = 'container'
    audit('convert_to_containers', 'stock', s.stock_id, { tracking_mode: 'bottle' }, { tracking_mode: 'container' }, data.reason)
    return { ok: true }
  },

  containers: async (params = {}) => {
    let list = clone(state.containers)
    if (params.batch_id) list = list.filter((c) => c.batch_id === Number(params.batch_id))
    if (params.status) list = list.filter((c) => c.status === Number(params.status))
    if (params.keyword) {
      const k = String(params.keyword).toLowerCase()
      list = list.filter((c) => (c.container_code || '').toLowerCase().includes(k))
    }
    return list
  },
  container: async (id) => {
    const c = state.containers.find((x) => x.id === Number(id))
    if (!c) fail(404, '容器不存在')
    return clone(c)
  },
  createContainer: async (data) => {
    const c = {
      id: nextId(), status: 1, status_name: '未开封', opened_at: null, opened_by: null,
      opened_expiry_date: null, quantity_status: 'confirmed', created_at: now(),
      ...data, remaining_quantity: String(data.initial_quantity)
    }
    const b = batchById(c.batch_id)
    const m = b ? materialById(b.material_id) : null
    c.batch_no = b?.batch_no
    c.material_code = m?.code
    c.material_name = m?.name
    c.batch_expiry_date = b?.expiry_date
    c.effective_expiry_date = b?.expiry_date
    state.containers.push(c)
    audit('container_create', 'container', c.id, null, { container_code: c.container_code })
    return clone(c)
  },
  openContainer: async (id, data) => {
    const idem = idemCheck(data.request_id, { ...data, container_id: Number(id) })
    if (idem.hit) return { ...idem.result, duplicate: true }
    const c = state.containers.find((x) => x.id === Number(id))
    if (!c) fail(404, '容器不存在')
    if (c.status !== 1) fail(400, '只有未开封的容器才能开瓶')
    if (c.quantity_status === 'pending_count') fail(400, '容器余量待盘点，不能开瓶')
    const b = batchById(c.batch_id)
    if (b?.expiry_date && b.expiry_date < today()) fail(400, '所属批次已过期，不能开瓶')
    c.status = 2
    c.status_name = '使用中'
    c.opened_at = now()
    c.opened_by = 'admin'
    let opened = data.opened_expiry_date
    if (!opened && data.opened_shelf_life_days) opened = offsetDays(Number(data.opened_shelf_life_days))
    if (!opened) opened = offsetDays(30)
    c.opened_expiry_date = opened
    // 实际使用截止 = 原始有效期与开瓶有效期较早者
    c.effective_expiry_date = b?.expiry_date && b.expiry_date < opened ? b.expiry_date : opened
    const s = stockByBatch(c.batch_id)
    if (s) stockLog(s, 6, 0, c.quantity_unit, c.remaining_quantity, c.remaining_quantity, { container_id: c.id, reason: data.reason })
    audit('container_open', 'container', c.id, { status: 1 }, { status: 2, effective_expiry_date: c.effective_expiry_date }, data.reason)
    const result = { ok: true, container_id: c.id, status: 2, effective_expiry_date: c.effective_expiry_date, opened_expiry_date: c.opened_expiry_date, duplicate: false }
    idemRegister(data.request_id, idem.fingerprint, result)
    return result
  },
  finishContainer: async (id) => {
    const c = state.containers.find((x) => x.id === Number(id))
    if (!c) fail(404, '容器不存在')
    c.status = 3
    c.status_name = '已耗尽'
    c.remaining_quantity = '0'
    audit('container_finish', 'container', c.id, null, { status: 3 })
    return { ok: true }
  },

  projects: async () => clone(state.projects),
  project: async (id) => {
    const p = state.projects.find((x) => x.id === Number(id))
    if (!p) fail(404, '检定项目不存在')
    return clone(p)
  },
  createProject: async (data) => {
    const p = { id: nextId(), status: 1, verification_status: 'pending', data_source: 'manual', created_at: now(), ...data }
    state.projects.push(p)
    audit('project_create', 'project', p.id, null, { code: p.code })
    return clone(p)
  },
  updateProject: async (id, data) => {
    const p = state.projects.find((x) => x.id === Number(id))
    if (!p) fail(404, '检定项目不存在')
    Object.assign(p, data)
    audit('project_update', 'project', p.id, null, data)
    return clone(p)
  },
  deleteProject: async (id) => {
    const p = state.projects.find((x) => x.id === Number(id))
    if (!p) fail(404, '检定项目不存在')
    if (state.projectMaterials.some((x) => x.project_id === p.id)) fail(409, '该项目已关联物质，不能删除')
    state.projects = state.projects.filter((x) => x.id !== p.id)
    audit('project_delete', 'project', p.id, { code: p.code }, null)
    return { ok: true }
  },
  disableProject: async (id) => {
    const p = state.projects.find((x) => x.id === Number(id))
    if (!p) fail(404, '检定项目不存在')
    p.status = 2
    return clone(p)
  },
  enableProject: async (id) => {
    const p = state.projects.find((x) => x.id === Number(id))
    if (!p) fail(404, '检定项目不存在')
    p.status = 1
    return clone(p)
  },
  projectMaterials: async (id) => {
    return state.projectMaterials.filter((x) => x.project_id === Number(id)).map((l) => {
      const m = materialById(l.material_id)
      return { ...clone(l), material_code: m?.code, material_name: m?.name }
    })
  },
  addProjectMaterial: async (id, data) => {
    state.projectMaterials.push({ project_id: Number(id), ...data })
    audit('project_material_add', 'project', Number(id), null, data)
    return { ok: true }
  },
  updateProjectMaterial: async (id, materialId, data) => {
    const l = state.projectMaterials.find((x) => x.project_id === Number(id) && x.material_id === Number(materialId))
    if (!l) fail(404, '关联不存在')
    Object.assign(l, data)
    audit('project_material_update', 'project', Number(id), null, data)
    return { ok: true }
  },
  removeProjectMaterial: async (id, materialId) => {
    state.projectMaterials = state.projectMaterials.filter((x) => !(x.project_id === Number(id) && x.material_id === Number(materialId)))
    audit('project_material_remove', 'project', Number(id), null, { material_id: materialId })
    return { ok: true }
  },
  projectDevices: async (id) => {
    return state.projectDevices.filter((x) => x.project_id === Number(id)).map((l) => {
      const d = state.devices.find((x) => x.id === l.device_id)
      return d ? clone(d) : null
    }).filter(Boolean)
  },
  addProjectDevice: async (id, data) => {
    state.projectDevices.push({ project_id: Number(id), device_id: Number(data.device_id) })
    audit('project_device_add', 'project', Number(id), null, data)
    return { ok: true }
  },
  removeProjectDevice: async (id, deviceId) => {
    state.projectDevices = state.projectDevices.filter((x) => !(x.project_id === Number(id) && x.device_id === Number(deviceId)))
    audit('project_device_remove', 'project', Number(id), null, { device_id: deviceId })
    return { ok: true }
  },
  projectTaskBrief: async (id, params = {}) => projectTaskBrief(id, params.planned_date, Number(params.task_quantity ?? 1)),

  devices: async () => clone(state.devices),
  device: async (id) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) fail(404, '设备不存在')
    return clone(d)
  },
  createDevice: async (data) => {
    const d = { id: nextId(), status: 1, verification_status: 'pending', data_source: 'manual', ...data }
    state.devices.push(d)
    audit('device_create', 'device', d.id, null, { name: d.name })
    return clone(d)
  },
  updateDevice: async (id, data) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) fail(404, '设备不存在')
    Object.assign(d, data)
    audit('device_update', 'device', d.id, null, data)
    return clone(d)
  },
  disableDevice: async (id) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) fail(404, '设备不存在')
    d.status = 2
    return clone(d)
  },
  enableDevice: async (id) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) fail(404, '设备不存在')
    d.status = 1
    return clone(d)
  },
  deviceCertificates: async (id) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) return []
    return d.cert_no ? [{ id: d.id, cert_type: 'assessment', cert_no: d.cert_no, issued_by: '浙江省计量科学研究院', valid_from: d.cert_valid_from, valid_to: d.cert_valid_to, file_name: null }] : []
  },
  uploadDeviceCert: async (id, file, certType) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) fail(404, '设备不存在')
    audit('device_cert_upload', 'device', d.id, null, { cert_type: certType, file: file?.name })
    return { ok: true, id: nextId() }
  },
  deviceCertFileUrl: (deviceId, certId) => `#/devices/${deviceId}/certificates/${certId}`,
  deviceMaterials: async (id) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) return []
    return state.projectMaterials
      .filter((pm) => state.projectDevices.some((pd) => pd.device_id === d.id && pd.project_id === pm.project_id))
      .map((pm) => {
        const m = materialById(pm.material_id)
        return m ? { material_id: m.id, material_code: m.code, material_name: m.name, requirement_type: pm.requirement_type } : null
      }).filter(Boolean)
  },
  deviceTaskBrief: async (id, params = {}) => {
    const d = state.devices.find((x) => x.id === Number(id))
    if (!d) fail(404, '设备不存在')
    const on = params.planned_date || today()
    const taskQuantity = Number(params.task_quantity ?? 1)
    const pids = state.projectDevices.filter((x) => x.device_id === d.id).map((x) => x.project_id)
    const materials = state.projectMaterials
      .filter((pm) => pids.includes(pm.project_id))
      .map((pm) => materialBrief(materialById(pm.material_id), on, taskQuantity, pm.project_id))
      .filter(Boolean)
    let calibration = 'unknown'
    let note = '校准日期待补录'
    if (d.next_verification_date) {
      calibration = d.next_verification_date < on ? 'expired' : 'valid'
      note = calibration === 'expired' ? `校准/检定已于 ${d.next_verification_date} 过期` : `校准有效期至 ${d.next_verification_date}`
    }
    const certOk = !d.cert_valid_to || d.cert_valid_to >= on
    const blockReasons = []
    const readyReasons = []
    if (calibration === 'expired') blockReasons.push(`设备校准/检定已过期（${d.next_verification_date}）`)
    else if (calibration === 'unknown') blockReasons.push('设备校准日期待补录')
    else readyReasons.push('设备校准有效')
    if (!certOk) blockReasons.push(`考核证书已于 ${d.cert_valid_to} 过期`)
    for (const mb of materials) {
      if (mb.requirement_type !== 'required') continue
      if (mb.status === 'sufficient') readyReasons.push(`${mb.material_name}：库存充足`)
      else blockReasons.push(`${mb.material_name}：${mb.status}`)
    }
    return {
      device: clone(d),
      planned_date: on,
      device_cert_ok: certOk,
      device_cert_note: d.cert_valid_to ? (certOk ? `考核证书有效至 ${d.cert_valid_to}` : `考核证书已于 ${d.cert_valid_to} 过期`) : '考核证书待补录',
      calibration_status: calibration,
      calibration_note: note,
      materials,
      task_ready: blockReasons.length === 0,
      ready_reasons: readyReasons,
      block_reasons: blockReasons,
      summary: blockReasons.length ? `任务暂不可开展：${blockReasons.join('；')}` : `任务可以开展：${readyReasons.join('；')}`
    }
  },

  certificates: async (params = {}) => {
    let list = clone(state.certificates)
    if (params.batch_id) list = list.filter((c) => c.batch_id === Number(params.batch_id))
    if (params.keyword) {
      const k = String(params.keyword).toLowerCase()
      list = list.filter((c) => [c.material_code, c.material_name, c.original_filename, c.cert_no].some((x) => (x || '').toLowerCase().includes(k)))
    }
    if (params.verification_status) list = list.filter((c) => c.verification_status === params.verification_status)
    return list.slice(params.offset ?? 0, (params.offset ?? 0) + (params.limit ?? 200))
  },
  certificate: async (id) => {
    const c = state.certificates.find((x) => x.id === Number(id))
    if (!c) fail(404, '证书不存在')
    return clone(c)
  },
  uploadCertificate: async (file) => {
    const c = {
      id: nextId(), batch_id: null, batch_no: null, material_code: null, material_name: null,
      cert_version: null, cert_no: null, file_path: 'uploads/' + file?.name, original_filename: file?.name,
      file_sha256: 'mock-' + nextId(), file_size: file?.size ?? 0, issued_by: null, issued_date: null,
      is_current: 1, duplicate_of_id: null, verification_status: 'pending_extraction',
      data_source: 'certificate', created_at: now()
    }
    state.certificates.unshift(c)
    audit('certificate_upload', 'certificate', c.id, null, { filename: c.original_filename })
    return { ok: true, certificate_id: c.id, id: c.id, status: 'pending_extraction', duplicate: false }
  },
  certificateFileUrl: (id) => `#/certificates/${id}/file`,
  certificateHistory: async (id) => {
    const c = state.certificates.find((x) => x.id === Number(id))
    return {
      certificate: clone(c),
      extractions: c?.verification_status === 'pending' ? [{
        id: nextId(), status: 'pending', submitted_at: now(), submitted_by: 'agent',
        payload: { material: { code: c.material_code, name: c.material_name }, batch: { batch_no: c.batch_no } }
      }] : [],
      audit: clone(state.auditLogs.filter((a) => a.target_type === 'certificate' && a.target_id === Number(id)))
    }
  },
  certificateVersions: async (id) => {
    const c = state.certificates.find((x) => x.id === Number(id))
    if (!c) return []
    return [clone(c)]
  },
  certificateIntegrity: async (id) => {
    const c = state.certificates.find((x) => x.id === Number(id))
    if (!c) fail(404, '证书不存在')
    return { certificate_id: c.id, exists: true, sha_match: true, pdf_magic_ok: true, status: 'ok', file_size: c.file_size, file_sha256: c.file_sha256 }
  },
  submitExtraction: async (id, data) => {
    const c = state.certificates.find((x) => x.id === Number(id))
    if (!c) fail(404, '证书不存在')
    if (!data?.material?.name) fail(400, '识别结果缺少物质名称')
    if (!data?.batch?.batch_no) fail(400, '识别结果缺少批次编号')
    if (!data?.batch?.expiry_date) fail(400, '识别结果缺少有效期，正式档案必须有有效期')
    if (!data?.values?.length) fail(400, '识别结果至少需要一条定值')
    c.verification_status = 'pending'
    c.material_code = data.material.code || c.material_code
    c.material_name = data.material.name
    c.batch_no = data.batch.batch_no
    audit('certificate_extraction', 'certificate', c.id, null, { batch_no: data.batch.batch_no })
    return { ok: true, status: 'pending', message: '识别草稿已保存，等待管理员人工确认' }
  },
  confirmCertificate: async (id) => {
    const c = state.certificates.find((x) => x.id === Number(id))
    if (!c) fail(404, '证书不存在')
    if (c.verification_status !== 'pending') fail(400, '只有待确认的识别草稿才能确认')
    c.verification_status = 'verified'
    // 建档：物质 + 批次 + 待盘点库存卡
    let m = state.materials.find((x) => x.code === c.material_code)
    if (!m) {
      m = { id: nextId(), code: c.material_code, name: c.material_name, status: 1, verification_status: 'certificate_verified', data_source: 'certificate', created_at: now(), updated_at: now() }
      state.materials.push(m)
    }
    const b = { id: nextId(), material_id: m.id, batch_no: c.batch_no, certification_date: null, expiry_date: offsetDays(365), status: 1, verification_status: 'verified', data_source: 'certificate', remark: '由证书确认建档' }
    state.batches.push(b)
    c.batch_id = b.id
    state.stocks.push(refreshStock({
      stock_id: nextId(), batch_id: b.id, batch_no: b.batch_no, material_id: m.id,
      material_code: m.code, material_name: m.name, quantity: 0, min_quantity: null, location: null,
      expiry_date: b.expiry_date, days_to_expiry: null, batch_status: 1, material_status: 1,
      verification_status: 'verified', quantity_status: 'pending_count', tracking_mode: 'bottle'
    }))
    audit('certificate_confirm', 'certificate', c.id, { verification_status: 'pending' }, { verification_status: 'verified', material_id: m.id, batch_id: b.id })
    return { ok: true, material_id: m.id, batch_id: b.id, stock_quantity_status: 'pending_count', message: '已建档，库存卡为待盘点状态（证书不能证明实际库存）' }
  },
  rejectCertificate: async (id, reason) => {
    const c = state.certificates.find((x) => x.id === Number(id))
    if (!c) fail(404, '证书不存在')
    c.verification_status = 'rejected'
    audit('certificate_reject', 'certificate', c.id, null, { verification_status: 'rejected' }, reason)
    return { ok: true }
  },

  verificationRequests: async () => [],
  verificationRequest: async (id) => fail(404, '核验申请不存在'),
  createVerificationRequest: async (data) => ({ ok: true, id: nextId(), ...data }),
  confirmVerificationRequest: async (id) => ({ ok: true }),
  rejectVerificationRequest: async (id) => ({ ok: true }),

  alertsOverview: async () => alertsOverview(),
  alertsSummary: async () => alertsSummary(),
  expiryAlerts: async (days = 90) => expiryAlerts(days),
  stockAlerts: async () => stockAlerts(),
  deviceCertAlerts: async () => deviceCertAlerts(),
  alertEvents: async (params = {}) => {
    let list = clone(state.alertEvents)
    if (params.status) list = list.filter((a) => a.status === params.status)
    if (params.alert_type) list = list.filter((a) => a.alert_type === params.alert_type)
    return list
  },
  ackAlert: async (id) => {
    const a = state.alertEvents.find((x) => x.id === Number(id))
    if (!a) fail(404, '预警不存在')
    a.acknowledged_at = now()
    audit('alert_ack', 'alert', a.id, null, { acknowledged_at: a.acknowledged_at })
    return { ok: true, id: a.id }
  },
  resolveAlert: async (id) => {
    const a = state.alertEvents.find((x) => x.id === Number(id))
    if (!a) fail(404, '预警不存在')
    a.status = 'resolved'
    a.resolved_at = now()
    a.handled_at = now()
    a.handled_by = 'admin'
    audit('alert_resolve', 'alert', a.id, { status: 'open' }, { status: 'resolved' })
    return { ok: true, id: a.id }
  },
  runAlerts: async () => {
    audit('alert_run', 'alert', null, null, { created: 0 }, null, 'scheduler')
    return { ok: true, result: { created: 0, updated: 7 } }
  },
  alertConfig: async () => ({ expiry_days: [7, 30, 60, 90], low_stock_enabled: true, device_cert_days: 90 }),
  updateAlertConfig: async (data) => ({ ok: true, ...data }),

  purchaseSuggestions: async (params = {}) => purchaseSuggestions(params),
  inTransit: async () => clone(state.inTransit),
  createInTransit: async (data) => {
    const m = materialById(data.material_id)
    const row = { id: nextId(), status: 'in_transit', material_code: m?.code, material_name: m?.name, ...data }
    state.inTransit.push(row)
    audit('purchase_in_transit_create', 'purchase', row.id, null, data)
    return clone(row)
  },
  arriveInTransit: async (id) => {
    const row = state.inTransit.find((x) => x.id === Number(id))
    if (!row) fail(404, '在途记录不存在')
    row.status = 'arrived'
    audit('purchase_arrive', 'purchase', row.id, { status: 'in_transit' }, { status: 'arrived' })
    return { ok: true }
  },

  unitConversions: async () => clone(D.unitConversions),
  createUnitConversion: async (data) => {
    const row = { id: nextId(), ...data }
    D.unitConversions.push(row)
    return clone(row)
  },
  updateUnitConversion: async (id, data) => ({ ok: true, id, ...data }),
  deleteUnitConversion: async (id) => ({ ok: true }),

  dataQualitySummary: async () => dataQualitySummary(),
  dataQualityIssues: async (params = {}) => {
    let list = clone(D.qualityIssues)
    if (params.level) list = list.filter((i) => i.level === params.level)
    if (params.check) list = list.filter((i) => i.check === params.check)
    return { items: list, total: list.length, page: params.page ?? 1, page_size: params.page_size ?? 50 }
  },

  users: async () => clone(state.users),
  createUser: async (data) => {
    const u = { id: nextId(), status: 1, last_login_at: null, created_at: now(), role_name: { 1: '管理员', 2: '操作员', 3: '查询员' }[data.role], ...data }
    delete u.password
    state.users.push(u)
    audit('user_create', 'user', u.id, null, { username: u.username, role: u.role })
    return clone(u)
  },
  updateUser: async (id, data) => {
    const u = state.users.find((x) => x.id === Number(id))
    if (!u) fail(404, '用户不存在')
    Object.assign(u, data)
    if (data.role) u.role_name = { 1: '管理员', 2: '操作员', 3: '查询员' }[data.role]
    audit('user_update', 'user', u.id, null, data)
    return clone(u)
  },
  disableUser: async (id) => {
    const u = state.users.find((x) => x.id === Number(id))
    if (!u) fail(404, '用户不存在')
    u.status = 2
    audit('user_disable', 'user', u.id, { status: 1 }, { status: 2 })
    return { ok: true }
  },
  enableUser: async (id) => {
    const u = state.users.find((x) => x.id === Number(id))
    if (!u) fail(404, '用户不存在')
    u.status = 1
    audit('user_enable', 'user', u.id, { status: 2 }, { status: 1 })
    return { ok: true }
  },
  resetPassword: async (id) => ({ ok: true }),

  auditLogs: async (params = {}) => {
    let list = clone(state.auditLogs)
    if (params.action) list = list.filter((a) => a.action === params.action)
    if (params.target_type) list = list.filter((a) => a.target_type === params.target_type)
    if (params.username) list = list.filter((a) => (a.username_snapshot || '').includes(params.username))
    if (params.request_id) list = list.filter((a) => (a.request_id || '').includes(params.request_id))
    return list.slice(params.offset ?? 0, (params.offset ?? 0) + (params.limit ?? 200))
  },
  auditActions: async () => [...new Set(state.auditLogs.map((a) => a.action))]
}

/** 重置演示数据到初始状态 */
export function resetMock() {
  idemStore.clear()
  state.materials = clone(D.materials)
  state.batches = clone(D.batches)
  state.stocks = clone(D.stocks)
  state.containers = clone(D.containers)
  state.devices = clone(D.devices)
  state.projects = clone(D.projects)
  state.projectMaterials = clone(D.projectMaterials)
  state.projectDevices = clone(D.projectDevices)
  state.certificates = clone(D.certificates)
  state.batchValues = clone(D.batchValues)
  state.stockLogs = clone(D.stockLogs)
  state.auditLogs = clone(D.auditLogs)
  state.users = clone(D.users)
  state.alertEvents = clone(D.alertEvents)
  state.inTransit = clone(D.inTransit)
  state.stocks.forEach(refreshStock)
}
