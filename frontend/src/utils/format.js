// 数据展示工具：处理后端的 Decimal 字符串、null、日期
// 后端约定见《00_前端必读》第六节

/** 高精度数值（后端 Decimal 序列化为字符串，如 "5.000000000000" / "1.00E-7"）转数字用于展示 */
export function num(v) {
  if (v === null || v === undefined || v === '') return null
  const n = Number(v)
  return Number.isNaN(n) ? null : n
}

/** 数量展示：去掉多余小数位，null 显示「待补录」 */
export function qty(v, { fallback = '—', maxFrac = 4 } = {}) {
  if (v === null || v === undefined || v === '') return fallback
  const n = Number(v)
  if (Number.isNaN(n)) return String(v)
  if (Number.isInteger(n)) return String(n)
  // 科学计数法保留原样，避免 1.00E-7 被显示成 0
  if (Math.abs(n) < 1e-6 && n !== 0) return String(v)
  return String(Number(n.toFixed(maxFrac)))
}

/** 标准值展示：保留原始精度字符串（标准值不能被四舍五入） */
export function stdValue(v, fallback = '—') {
  if (v === null || v === undefined || v === '') return fallback
  return String(v)
}

/** null 一律按「未填写」展示，不展示 undefined 或空串 */
export function text(v, fallback = '—') {
  if (v === null || v === undefined || v === '') return fallback
  return String(v)
}

/** 日期展示：后端 YYYY-MM-DD；null → 待补录 */
export function date(v, fallback = '待补录') {
  if (!v) return fallback
  return String(v).slice(0, 10)
}

/** 时间展示：后端 YYYY-MM-DD HH:MM:SS */
export function datetime(v, fallback = '—') {
  if (!v) return fallback
  return String(v).replace('T', ' ').slice(0, 19)
}

/** 距到期天数 → 文本 + 语义色 */
export function daysText(days) {
  if (days === null || days === undefined || days === '') return { text: '待补录', type: 'info' }
  const d = Number(days)
  if (Number.isNaN(d)) return { text: '—', type: 'info' }
  if (d < 0) return { text: `已过期 ${Math.abs(d)} 天`, type: 'danger' }
  if (d === 0) return { text: '今天到期', type: 'danger' }
  if (d <= 30) return { text: `剩 ${d} 天`, type: 'warning' }
  return { text: `剩 ${d} 天`, type: 'success' }
}

/** 库存数量展示：区分「0」和「待盘点（未知）」 */
export function stockText(row) {
  if (row?.quantity_status === 'pending_count') return '待盘点（未知）'
  return qty(row?.quantity, { fallback: '—' })
}

/** 可用库存判断：只有已盘点确认的才算数 */
export function isConfirmed(row) {
  return row?.quantity_status === 'confirmed'
}

/** 今天（本地）YYYY-MM-DD */
export function today() {
  const d = new Date()
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

/** 相对今天偏移 n 天的日期 */
export function offsetDays(n) {
  const d = new Date()
  d.setDate(d.getDate() + n)
  const p = (x) => String(x).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

/** 两个日期相差天数（b - a） */
export function diffDays(a, b) {
  const t1 = new Date(a + 'T00:00:00').getTime()
  const t2 = new Date(b + 'T00:00:00').getTime()
  return Math.round((t2 - t1) / 86400000)
}

/** 金额/数量合计：只累加同单位 */
export function sumSameUnit(list, getVal, getUnit) {
  const groups = {}
  for (const it of list) {
    const u = getUnit(it) || '—'
    const v = num(getVal(it))
    if (v === null) continue
    groups[u] = (groups[u] || 0) + v
  }
  return groups
}

/** JSON 字段（审计日志 before_data/after_data）安全展示 */
export function jsonText(v) {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'string') {
    try {
      return JSON.stringify(JSON.parse(v), null, 2)
    } catch {
      return v
    }
  }
  try {
    return JSON.stringify(v, null, 2)
  } catch {
    return String(v)
  }
}
