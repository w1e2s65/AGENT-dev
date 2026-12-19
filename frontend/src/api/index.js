// API 统一出口：真实后端 / 脱机演示 双模式
// 后端未启动（没装 MySQL）时自动降级到 mock，保证演示不翻车
import { ref } from 'vue'
import { api as httpApi } from './http'
import { api as mockApi, resetMock } from '../mock'
import { API_BASE } from './client'

const MODE_KEY = 'srm-api-mode'

/** auto = 探测后端，不通则用 mock；real = 强制连后端；mock = 强制脱机 */
export const mode = ref(localStorage.getItem(MODE_KEY) || 'auto')
export const backendOnline = ref(false)
export const probing = ref(false)

let impl = mockApi

/** 探测后端是否可用（不走带拦截器的 client，失败是正常降级分支，不弹错） */
export async function probeBackend() {
  probing.value = true
  try {
    const ctrl = new AbortController()
    const timer = setTimeout(() => ctrl.abort(), 2500)
    const r = await fetch(`${API_BASE}/api/health`, { signal: ctrl.signal })
    clearTimeout(timer)
    const data = await r.json().catch(() => null)
    backendOnline.value = r.ok && data?.status === 'ok'
  } catch {
    backendOnline.value = false
  } finally {
    probing.value = false
  }
  applyMode()
  return backendOnline.value
}

function applyMode() {
  if (mode.value === 'real') impl = httpApi
  else if (mode.value === 'mock') impl = mockApi
  else impl = backendOnline.value ? httpApi : mockApi
}

export function setMode(m) {
  mode.value = m
  localStorage.setItem(MODE_KEY, m)
  applyMode()
}

export function isMock() {
  return impl === mockApi
}

export { resetMock, API_BASE }

/** 当前生效的 API：所有页面只调这个 */
export const api = new Proxy(
  {},
  {
    get(_, name) {
      const fn = impl[name]
      if (typeof fn !== 'function') {
        return () => Promise.reject(new Error(`接口未实现：${String(name)}`))
      }
      return (...args) => fn(...args)
    }
  }
)

export default api
