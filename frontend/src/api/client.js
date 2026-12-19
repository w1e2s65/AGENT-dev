// HTTP 客户端：对接数据后端（FastAPI）
// 约定见后端《00_前端必读》：Bearer token、错误码语义、request_id 幂等
import axios from 'axios'
import { ElMessage } from 'element-plus'

// 后端地址：真实环境 8000，演示环境 8002
export const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8002'
export const TOKEN_KEY = 'std_token'
export const USER_KEY = 'std_user'

export const client = axios.create({
  baseURL: API_BASE,
  timeout: 20000
})

// 请求拦截：带 token
client.interceptors.request.use((cfg) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  return cfg
})

// 响应拦截：按后端状态码约定统一处理
client.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err?.response?.status
    const detail = err?.response?.data?.detail

    if (status === 401) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      if (!location.hash.startsWith('#/login')) location.hash = '#/login'
      ElMessage.error(typeof detail === 'string' ? detail : '登录已失效，请重新登录')
    } else if (status === 403) {
      ElMessage.error(`无权限：${typeof detail === 'string' ? detail : '当前角色不能执行该操作'}`)
    } else if (status === 400) {
      // 业务校验失败，detail 是中文原因，直接转述
      ElMessage.error(typeof detail === 'string' ? detail : '操作失败')
    } else if (status === 409) {
      const msg = typeof detail === 'string' ? detail : '请检查后重试'
      // 幂等键冲突：同一个 request_id 用了不同参数，必须换新的才能重提
      if (msg.includes('request_id') || msg.includes('幂等') || msg.includes('已用于不同')) {
        ElMessage.warning('该请求号已用于不同参数，请核对后重新提交（将使用新的请求号）')
      } else {
        ElMessage.warning(`冲突：${msg}`)
      }
    } else if (status === 422) {
      const first = Array.isArray(detail) ? detail[0] : null
      ElMessage.error(first ? `参数错误：${first.loc?.join('.')} ${first.msg}` : '请检查表单填写')
    } else if (status === 503) {
      ElMessage.error('后端服务配置异常，请联系后端同学')
    } else if (!err.response) {
      ElMessage.error('连不上后端服务，请确认后端已启动')
    }
    return Promise.reject(err)
  }
)

/** 每次「业务操作」生成一个幂等 ID；同一操作重试必须复用同一个 */
export function newRequestId() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID()
  return 'rid-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10)
}

/** 后端错误信息转成可读文本 */
export function errText(e) {
  const d = e?.response?.data?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d) && d[0]) return `${d[0].loc?.join('.') || ''} ${d[0].msg || ''}`.trim()
  return e?.message || '操作失败'
}

/**
 * 写库存结果提示：后端幂等命中时返回 duplicate:true（未重复扣减），要明确告诉用户
 * 见《00_前端必读》第四节
 */
export function stockResultMessage(res, okText = '操作成功') {
  if (res?.duplicate) {
    return { type: 'warning', text: '已提交过，未重复扣减（幂等保护）' }
  }
  return { type: 'success', text: okText }
}

export default client
