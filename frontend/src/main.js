import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import App from './App.vue'
import './styles/main.css'
import { probeBackend } from './api'
import { TOKEN_KEY, USER_KEY } from './api/client'

const routes = [
  { path: '/', redirect: '/dashboard' },
  { path: '/login', name: 'login', component: () => import('./views/LoginView.vue'), meta: { public: true, title: '登录' } },

  { path: '/dashboard', name: 'dashboard', component: () => import('./views/DashboardView.vue'), meta: { title: '数据看板', icon: 'DataBoard', order: 1, group: '总览' } },

  { path: '/materials', name: 'materials', component: () => import('./views/MaterialListView.vue'), meta: { title: '标准物质档案', icon: 'Files', order: 2, group: '档案' } },
  { path: '/materials/create', name: 'material-create', component: () => import('./views/MaterialEditView.vue'), meta: { title: '新增标准物质', hidden: true } },
  { path: '/materials/:id/edit', name: 'material-edit', component: () => import('./views/MaterialEditView.vue'), meta: { title: '编辑标准物质', hidden: true } },
  { path: '/materials/:id', name: 'material-detail', component: () => import('./views/MaterialDetailView.vue'), meta: { title: '物质详情', hidden: true } },

  { path: '/batches', name: 'batches', component: () => import('./views/BatchView.vue'), meta: { title: '批次管理', icon: 'Box', order: 3, group: '档案' } },
  { path: '/certificates', name: 'certificates', component: () => import('./views/CertificateView.vue'), meta: { title: '证书档案', icon: 'Document', order: 4, group: '档案' } },
  { path: '/certificates/:id', name: 'certificate-detail', component: () => import('./views/CertificateDetailView.vue'), meta: { title: '证书详情', hidden: true } },

  { path: '/stock', name: 'stock', component: () => import('./views/StockView.vue'), meta: { title: '库存台账', icon: 'Coin', order: 5, group: '库存' } },
  { path: '/containers', name: 'containers', component: () => import('./views/ContainerView.vue'), meta: { title: '单瓶余量', icon: 'Goblet', order: 6, group: '库存' } },
  { path: '/stock-logs', name: 'stock-logs', component: () => import('./views/StockLogView.vue'), meta: { title: '使用记录', icon: 'List', order: 7, group: '库存' } },

  { path: '/task-brief', name: 'task-brief', component: () => import('./views/TaskBriefView.vue'), meta: { title: '检定任务一查', icon: 'Checked', order: 8, group: '业务' } },
  { path: '/alerts', name: 'alerts', component: () => import('./views/AlertView.vue'), meta: { title: '预警中心', icon: 'Bell', order: 9, group: '业务' } },
  { path: '/purchase', name: 'purchase', component: () => import('./views/PurchaseView.vue'), meta: { title: '采购建议', icon: 'ShoppingCart', order: 10, group: '业务' } },
  { path: '/projects', name: 'projects', component: () => import('./views/ProjectView.vue'), meta: { title: '检定项目', icon: 'Collection', order: 11, group: '业务' } },
  { path: '/devices', name: 'devices', component: () => import('./views/DeviceView.vue'), meta: { title: '配套设备', icon: 'Monitor', order: 12, group: '业务' } },

  { path: '/trace', name: 'trace', component: () => import('./views/TraceView.vue'), meta: { title: '全生命周期追溯', icon: 'Share', order: 13, group: '追溯' } },
  { path: '/stats', name: 'stats', component: () => import('./views/StatsView.vue'), meta: { title: '消耗统计', icon: 'TrendCharts', order: 14, group: '追溯' } },
  { path: '/data-quality', name: 'data-quality', component: () => import('./views/DataQualityView.vue'), meta: { title: '数据质量', icon: 'Warning', order: 15, group: '追溯' } },

  { path: '/agent', name: 'agent', component: () => import('./views/AgentView.vue'), meta: { title: '智能助手', icon: 'ChatDotRound', order: 16, group: '智能' } },

  { path: '/users', name: 'users', component: () => import('./views/UserView.vue'), meta: { title: '用户与权限', icon: 'User', order: 17, group: '系统', adminOnly: true } },
  { path: '/audit', name: 'audit', component: () => import('./views/AuditView.vue'), meta: { title: '操作审计', icon: 'Tickets', order: 18, group: '系统', adminOnly: true } },
  { path: '/unit-conversions', name: 'unit-conversions', component: () => import('./views/UnitConversionView.vue'), meta: { title: '单位换算', icon: 'Switch', order: 19, group: '系统' } }
]

const router = createRouter({ history: createWebHashHistory(), routes })

router.beforeEach((to) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (!to.meta.public && !token) return '/login'
  if (to.meta.public && token) return '/dashboard'
  if (to.meta.adminOnly) {
    try {
      const u = JSON.parse(localStorage.getItem(USER_KEY) || 'null')
      if (u && u.role !== 1) return '/dashboard'
    } catch {
      return '/login'
    }
  }
  document.title = `${to.meta.title || '标准物质智能管理系统'} · 质科院`
  return true
})

const app = createApp(App)
for (const [key, comp] of Object.entries(ElementPlusIconsVue)) app.component(key, comp)
app.use(ElementPlus, { locale: zhCn })
app.use(router)

// 启动前先探测后端，决定走真实接口还是脱机演示
probeBackend().finally(() => {
  app.mount('#app')
})
