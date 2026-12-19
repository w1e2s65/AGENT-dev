// 后端接口封装：路径与参数全部按 openapi.json（V2.4.0）
// 真实模式走 HTTP；脱机模式（后端未启动）走 mock，见 index.js
import client, { newRequestId } from './client'

const get = (url, params) => client.get(url, { params }).then((r) => r.data)
const post = (url, data, cfg) => client.post(url, data, cfg).then((r) => r.data)
const put = (url, data) => client.put(url, data).then((r) => r.data)
const del = (url) => client.delete(url).then((r) => r.data)

export const api = {
  // ---------- 健康检查与登录 ----------
  health: () => get('/api/health'),
  login: (username, password) => post('/api/auth/login', { username, password }),
  me: () => get('/api/auth/me'),

  // ---------- 统计总览 ----------
  statsOverview: () => get('/api/stats/overview'),
  statsConsumption: (params = {}) => get('/api/stats/consumption', { material_id: 0, months: 6, ...params }),
  statsByProject: (params = {}) => get('/api/stats/by-project', params),
  statsByOperator: (params = {}) => get('/api/stats/by-operator', params),
  statsByBatch: (params = {}) => get('/api/stats/by-batch', params),

  // ---------- 标准物质档案 ----------
  materials: (params = {}) => get('/api/materials', { keyword: '', status: 0, ...params }),
  material: (id) => get(`/api/materials/${id}`),
  createMaterial: (data) => post('/api/materials', data),
  updateMaterial: (id, data) => put(`/api/materials/${id}`, data),
  deleteMaterial: (id) => del(`/api/materials/${id}`),
  disableMaterial: (id) => post(`/api/materials/${id}/disable`),
  enableMaterial: (id) => post(`/api/materials/${id}/enable`),
  materialComponents: (id) => get(`/api/materials/${id}/components`),
  materialTrace: (id) => get(`/api/materials/${id}/trace`),
  materialTraceability: (id) => get(`/api/materials/${id}/traceability`),

  // ---------- 批次 ----------
  batches: (params = {}) => get('/api/batches', { material_id: 0, keyword: '', ...params }),
  batch: (id) => get(`/api/batches/${id}`),
  createBatch: (data) => post('/api/batches', data),
  updateBatch: (id, data) => put(`/api/batches/${id}`, data),
  deleteBatch: (id) => del(`/api/batches/${id}`),
  disableBatch: (id) => post(`/api/batches/${id}/disable`),
  enableBatch: (id) => post(`/api/batches/${id}/enable`),
  batchValues: (id) => get(`/api/batches/${id}/values`),
  createBatchValue: (id, data) => post(`/api/batches/${id}/values`, data),
  deleteBatchValue: (batchId, valueId) => del(`/api/batches/${batchId}/values/${valueId}`),
  batchTrace: (id) => get(`/api/batches/${id}/trace`),
  batchTraceability: (id) => get(`/api/batches/${id}/traceability`),

  // ---------- 库存 ----------
  // 写操作：request_id 由调用方在「一次业务操作」开始时生成并传入，
  // 失败重试必须复用同一个（后端幂等：同键同参 → duplicate:true 不重复扣减；
  // 同键不同参 → 409）。这里只在调用方没传时兜底生成一个。
  stock: (params = {}) => get('/api/stock', { keyword: '', ...params }),
  stockLogs: (params = {}) => get('/api/stock/logs', { batch_id: 0, limit: 100, ...params }),
  stockIn: (data) => post('/api/stock/in', { request_id: newRequestId(), ...data }),
  stockOut: (data) => post('/api/stock/out', { request_id: newRequestId(), ...data }),
  stockConsume: (data) => post('/api/stock/consume', { request_id: newRequestId(), ...data }),
  stockCheck: (data) => post('/api/stock/check', { request_id: newRequestId(), ...data }),
  stockScrap: (data) => post('/api/stock/scrap', { request_id: newRequestId(), ...data }),
  stockAdjust: (data) => post('/api/stock/adjust', { request_id: newRequestId(), ...data }),
  stockThreshold: (batchId, minQuantity) =>
    post('/api/stock/threshold', null, { params: { batch_id: batchId, min_quantity: minQuantity } }),
  convertToContainers: (data) => post('/api/stock/convert-to-containers', data),

  // ---------- 容器（单瓶余量） ----------
  containers: (params = {}) => get('/api/containers', { batch_id: 0, status: 0, keyword: '', ...params }),
  container: (id) => get(`/api/containers/${id}`),
  createContainer: (data) => post('/api/containers', data),
  openContainer: (id, data) => post(`/api/containers/${id}/open`, { request_id: newRequestId(), ...data }),
  finishContainer: (id, data) => post(`/api/containers/${id}/finish`, data),

  // ---------- 检定项目 ----------
  projects: (params = {}) => get('/api/projects', params),
  project: (id) => get(`/api/projects/${id}`),
  createProject: (data) => post('/api/projects', data),
  updateProject: (id, data) => put(`/api/projects/${id}`, data),
  deleteProject: (id) => del(`/api/projects/${id}`),
  disableProject: (id) => post(`/api/projects/${id}/disable`),
  enableProject: (id) => post(`/api/projects/${id}/enable`),
  projectMaterials: (id) => get(`/api/projects/${id}/materials`),
  addProjectMaterial: (id, data) => post(`/api/projects/${id}/materials`, data),
  updateProjectMaterial: (id, materialId, data) => put(`/api/projects/${id}/materials/${materialId}`, data),
  removeProjectMaterial: (id, materialId) => del(`/api/projects/${id}/materials/${materialId}`),
  projectDevices: (id) => get(`/api/projects/${id}/devices`),
  addProjectDevice: (id, data) => post(`/api/projects/${id}/devices`, data),
  removeProjectDevice: (id, deviceId) => del(`/api/projects/${id}/devices/${deviceId}`),
  projectTaskBrief: (id, params = {}) =>
    get(`/api/projects/${id}/task-brief`, { task_quantity: 1, ...params }),

  // ---------- 配套设备 ----------
  devices: (params = {}) => get('/api/devices', params),
  device: (id) => get(`/api/devices/${id}`),
  createDevice: (data) => post('/api/devices', data),
  updateDevice: (id, data) => put(`/api/devices/${id}`, data),
  disableDevice: (id) => post(`/api/devices/${id}/disable`),
  enableDevice: (id) => post(`/api/devices/${id}/enable`),
  deviceCertificates: (id) => get(`/api/devices/${id}/certificates`),
  uploadDeviceCert: (id, file, certType) => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('cert_type', certType)
    return post(`/api/devices/${id}/certificates/upload`, fd)
  },
  deviceCertFileUrl: (deviceId, certId) => `/api/devices/${deviceId}/certificates/${certId}/file`,
  deviceMaterials: (id) => get(`/api/devices/${id}/materials`),
  deviceTaskBrief: (id, params = {}) =>
    get(`/api/devices/${id}/task-brief`, { task_quantity: 1, ...params }),

  // ---------- 证书 ----------
  certificates: (params = {}) =>
    get('/api/certificates', { batch_id: 0, keyword: '', verification_status: '', limit: 200, offset: 0, ...params }),
  certificate: (id) => get(`/api/certificates/${id}`),
  uploadCertificate: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return post('/api/certificates/upload', fd)
  },
  certificateFileUrl: (id) => `/api/certificates/${id}/file`,
  certificateHistory: (id) => get(`/api/certificates/${id}/history`),
  certificateVersions: (id) => get(`/api/certificates/${id}/versions`),
  certificateIntegrity: (id) => get(`/api/certificates/${id}/integrity`),
  submitExtraction: (id, data) => post(`/api/certificates/${id}/extraction`, data),
  confirmCertificate: (id) => post(`/api/certificates/${id}/confirm`),
  rejectCertificate: (id, reason) => post(`/api/certificates/${id}/reject`, null, { params: { reason } }),

  // ---------- 人工核验申请 ----------
  verificationRequests: (params = {}) => get('/api/verification/requests', params),
  verificationRequest: (id) => get(`/api/verification/requests/${id}`),
  createVerificationRequest: (data) => post('/api/verification/requests', data),
  confirmVerificationRequest: (id, data) => post(`/api/verification/requests/${id}/confirm`, data),
  rejectVerificationRequest: (id, data) => post(`/api/verification/requests/${id}/reject`, data),

  // ---------- 预警 ----------
  alertsOverview: () => get('/api/alerts/overview'),
  alertsSummary: () => get('/api/alerts/summary'),
  expiryAlerts: (days = 90) => get('/api/alerts/expiry', { days }),
  stockAlerts: () => get('/api/alerts/stock'),
  deviceCertAlerts: () => get('/api/alerts/device-cert'),
  alertEvents: (params = {}) => get('/api/alerts', { status: 'open', ...params }),
  ackAlert: (id) => post(`/api/alerts/${id}/ack`),
  resolveAlert: (id) => post(`/api/alerts/${id}/resolve`),
  runAlerts: () => post('/api/alerts/run'),
  alertConfig: () => get('/api/alerts/config'),
  updateAlertConfig: (data) => put('/api/alerts/config', data),

  // ---------- 采购 ----------
  purchaseSuggestions: (params = {}) =>
    get('/api/purchase/suggestions', { window_days: 180, lead_days: 90, safety_days: 30, material_id: 0, ...params }),
  inTransit: (params = {}) => get('/api/purchase/in-transit', params),
  createInTransit: (data) => post('/api/purchase/in-transit', data),
  arriveInTransit: (id) => post(`/api/purchase/in-transit/${id}/arrive`),

  // ---------- 单位换算 ----------
  unitConversions: (params = {}) => get('/api/unit-conversions', params),
  createUnitConversion: (data) => post('/api/unit-conversions', data),
  updateUnitConversion: (id, data) => put(`/api/unit-conversions/${id}`, data),
  deleteUnitConversion: (id) => del(`/api/unit-conversions/${id}`),

  // ---------- 数据质量 ----------
  dataQualitySummary: () => get('/api/data-quality/summary'),
  dataQualityIssues: (params = {}) => get('/api/data-quality/issues', { page: 1, page_size: 50, ...params }),

  // ---------- 用户 ----------
  users: (params = {}) => get('/api/users', params),
  createUser: (data) => post('/api/users', data),
  updateUser: (id, data) => put(`/api/users/${id}`, data),
  disableUser: (id) => post(`/api/users/${id}/disable`),
  enableUser: (id) => post(`/api/users/${id}/enable`),
  resetPassword: (id, data) => post(`/api/users/${id}/reset-password`, data),

  // ---------- 审计 ----------
  auditLogs: (params = {}) => get('/api/audit/logs', { limit: 200, offset: 0, ...params }),
  auditActions: () => get('/api/audit/actions')
}

export default api
