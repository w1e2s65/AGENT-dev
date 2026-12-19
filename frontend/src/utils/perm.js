// 角色权限：按后端角色号判断按钮是否可用（1管理员 2操作员 3查询员）
// 后端要求 403 时前端按钮按角色禁用，见《00_前端必读》第五节
import { computed } from 'vue'
import { ROLE } from './dict'
import { USER_KEY } from '../api/client'

export function currentUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null')
  } catch {
    return null
  }
}

export const isAdmin = () => currentUser()?.role === ROLE.ADMIN
export const isOperator = () => {
  const r = currentUser()?.role
  return r === ROLE.ADMIN || r === ROLE.OPERATOR
}
export const isViewer = () => currentUser()?.role === ROLE.VIEWER

/** 响应式权限：页面里用 */
export function usePerm() {
  const user = computed(() => currentUser())
  return {
    user,
    isAdmin: computed(() => user.value?.role === ROLE.ADMIN),
    isOperator: computed(() => {
      const r = user.value?.role
      return r === ROLE.ADMIN || r === ROLE.OPERATOR
    }),
    isViewer: computed(() => user.value?.role === ROLE.VIEWER)
  }
}

/**
 * 各页面写操作的最低角色要求（对照后端 require_roles）
 * 1 = 仅管理员；2 = 操作员及以上；3 = 登录即可
 */
export const PERM = {
  // 档案维护：管理员
  materialWrite: ROLE.ADMIN,
  batchWrite: ROLE.ADMIN,
  projectWrite: ROLE.ADMIN,
  deviceWrite: ROLE.ADMIN,
  userManage: ROLE.ADMIN,
  auditView: ROLE.ADMIN,
  dataQuality: ROLE.ADMIN,
  unitConversionWrite: ROLE.ADMIN,
  alertResolve: ROLE.ADMIN,
  alertRun: ROLE.ADMIN,
  stockCheck: ROLE.ADMIN,
  stockScrap: ROLE.ADMIN,
  stockAdjust: ROLE.ADMIN,
  stockThreshold: ROLE.ADMIN,
  convertToContainers: ROLE.ADMIN,
  purchaseWrite: ROLE.ADMIN,
  certConfirm: ROLE.ADMIN,
  verificationConfirm: ROLE.ADMIN,
  // 库存日常操作：操作员及以上
  stockIn: ROLE.OPERATOR,
  stockOut: ROLE.OPERATOR,
  stockConsume: ROLE.OPERATOR,
  containerOpen: ROLE.OPERATOR,
  containerCreate: ROLE.OPERATOR,
  certUpload: ROLE.OPERATOR,
  alertAck: ROLE.OPERATOR
}

/** 能否执行：角色号越小权限越大 */
export function can(action) {
  const need = PERM[action]
  if (!need) return true
  const role = currentUser()?.role
  if (!role) return false
  return role <= need
}

/** 无权限时的提示文案 */
export function denyText(action) {
  const need = PERM[action]
  if (need === ROLE.ADMIN) return '需要管理员权限'
  if (need === ROLE.OPERATOR) return '需要操作员及以上权限'
  return '无权限'
}
