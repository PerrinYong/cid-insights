import { createRouter, createWebHistory, type RouteLocationGeneric } from 'vue-router'

import { hasAdminToken } from '@/data/admin-auth'
import OverviewView from '@/views/OverviewView.vue'

const defaultTitle = 'CID Insights · 中国独立开发者洞察'
const defaultDescription = '把中国独立开发者项目转化为可追踪、可比较、可用于行动的产品与技术洞察。'

const breadcrumbs = {
  projects: [{ label: '项目库', to: '/projects' }],
  analytics: [{ label: '数据与趋势', to: '/analytics' }],
  trends: [{ label: '数据与趋势', to: '/analytics' }, { label: '趋势分析', to: '/analytics/trends' }],
  relationships: [{ label: '数据与趋势', to: '/analytics' }, { label: '关系图谱', to: '/analytics/relationships' }],
  reports: [{ label: '分析报告', to: '/reports' }],
} as const

function redirect(path: string) {
  return (route: RouteLocationGeneric) => ({ path, query: route.query, hash: route.hash })
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'overview', component: OverviewView, meta: { navSection: 'overview', title: defaultTitle, description: defaultDescription } },
    { path: '/discover', redirect: (route) => ({ path: '/projects', query: { ...route.query, analysis: route.query.analysis ?? 'approved' }, hash: route.hash }) },
    { path: '/projects', name: 'projects', component: () => import('@/views/ProjectsView.vue'), meta: { navSection: 'projects', title: '项目库 · CID Insights', description: '搜索、筛选和比较中国独立开发者项目的产品、用户、商业与技术分析。' } },
    { path: '/projects/:id', name: 'project', component: () => import('@/views/ProjectView.vue'), meta: { navSection: 'projects', breadcrumbs: breadcrumbs.projects, title: '项目分析 · CID Insights', description: '查看项目解决的问题、产品机制、商业方式、技术实现、证据与未知边界。' } },

    { path: '/analytics', name: 'analytics', component: () => import('@/views/InsightsView.vue'), meta: { navSection: 'analytics', title: '数据与趋势 · CID Insights', description: '查看当前项目样本构成、月度新增、跨月趋势和维度关系。' } },
    { path: '/analytics/overview', name: 'analytics-overview', component: () => import('@/views/AnalyticsOverviewView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.analytics, title: '总体统计 · CID Insights', description: '查看截至当前完整月份的项目样本规模与主要构成。' } },
    { path: '/analytics/monthly', name: 'analytics-monthly', component: () => import('@/views/MonthlyObservationView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.analytics, title: '月度观察 · CID Insights', description: '查看完整自然月内新增收录项目及其构成。' } },
    { path: '/analytics/trends', name: 'trends', component: () => import('@/views/TrendsView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.analytics, title: '趋势分析 · CID Insights', description: '比较不同收录窗口的数量、占比变化、证据强度与代表项目。' } },
    { path: '/analytics/trends/:insightId', name: 'signal-detail', component: () => import('@/views/SignalDetailView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.trends, title: '趋势详情 · CID Insights', description: '查看趋势的窗口、数值、证据、代表项目和解释边界。' } },
    { path: '/analytics/relationships', name: 'relationships', component: () => import('@/views/LandscapeView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.analytics, title: '关系图谱 · CID Insights', description: '探索用户、任务、产品、商业和技术之间达到样本门槛的共同出现关系。' } },
    { path: '/analytics/relationships/associations', name: 'associations', component: () => import('@/views/AssociationsView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.relationships, title: '关联组合 · CID Insights' } },
    { path: '/analytics/relationships/:matrixId', name: 'matrix-detail', component: () => import('@/views/MatrixDetailView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.relationships, title: '关系矩阵详情 · CID Insights' } },

    { path: '/reports', name: 'reports', component: () => import('@/views/ReportsView.vue'), meta: { navSection: 'reports', title: '分析报告 · CID Insights', description: '阅读经过确定性校验的月度、长期趋势与专题分析结论。' } },
    { path: '/reports/:reportId', name: 'macro-report', component: () => import('@/views/MacroReportView.vue'), meta: { navSection: 'reports', breadcrumbs: breadcrumbs.reports, title: '分析报告 · CID Insights', description: '阅读经过确定性校验的结论、数据、图表、代表项目与限制。' } },

    { path: '/analytics/research/charts', name: 'chart-catalog', component: () => import('@/views/ChartCatalogView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.analytics, title: '完整研究图表 · CID Insights' } },
    { path: '/analytics/research/chart-datasets/:datasetId', name: 'chart-dataset', component: () => import('@/views/ChartDatasetView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.analytics, title: '完整图表数据 · CID Insights' } },
    { path: '/analytics/research/:collection', name: 'research-catalog', component: () => import('@/views/ResearchCatalogView.vue'), meta: { navSection: 'analytics', breadcrumbs: breadcrumbs.analytics, title: '完整研究数据 · CID Insights' } },

    { path: '/admin/login', name: 'admin-login', component: () => import('@/views/AdminLoginView.vue'), meta: { noIndex: true, title: '管理员登录 · CID Insights' } },
    { path: '/admin/data-methodology', name: 'admin-methodology', component: () => import('@/views/MethodologyView.vue'), meta: { requiresAdmin: true, noIndex: true, title: '数据与方法 · 管理员 · CID Insights' } },

    { path: '/insights', redirect: redirect('/analytics') },
    { path: '/insights/trends', redirect: redirect('/analytics/trends') },
    { path: '/insights/trends/:insightId', redirect: (route) => ({ path: `/analytics/trends/${String(route.params.insightId)}`, query: route.query, hash: route.hash }) },
    { path: '/insights/landscape', redirect: redirect('/analytics/relationships') },
    { path: '/insights/landscape/associations', redirect: redirect('/analytics/relationships/associations') },
    { path: '/insights/landscape/:matrixId', redirect: (route) => ({ path: `/analytics/relationships/${String(route.params.matrixId)}`, query: route.query, hash: route.hash }) },
    { path: '/insights/reports', redirect: redirect('/reports') },
    { path: '/insights/reports/:reportId', redirect: (route) => ({ path: `/reports/${String(route.params.reportId)}`, query: route.query, hash: route.hash }) },
    { path: '/trends', redirect: redirect('/analytics/trends') },
    { path: '/landscape', redirect: redirect('/analytics/relationships') },
    { path: '/data/research/charts', redirect: redirect('/analytics/research/charts') },
    { path: '/data/research/chart-datasets/:datasetId', redirect: (route) => ({ path: `/analytics/research/chart-datasets/${String(route.params.datasetId)}`, query: route.query, hash: route.hash }) },
    { path: '/data/research/:collection', redirect: (route) => ({ path: `/analytics/research/${String(route.params.collection)}`, query: route.query, hash: route.hash }) },
    { path: '/data', redirect: redirect('/admin/login') },
    { path: '/methodology', redirect: redirect('/admin/login') },
  ],
  scrollBehavior: (to, _from, savedPosition) => savedPosition ?? (to.hash ? { el: to.hash, top: 120 } : { top: 0 }),
})

router.beforeEach((route) => {
  if (route.meta.requiresAdmin && !hasAdminToken()) {
    return { path: '/admin/login', query: { redirect: route.fullPath } }
  }
})

router.afterEach((route) => {
  document.title = typeof route.meta.title === 'string' ? route.meta.title : defaultTitle
  document.querySelector<HTMLMetaElement>('meta[name="description"]')?.setAttribute('content', typeof route.meta.description === 'string' ? route.meta.description : defaultDescription)
  const robots = document.querySelector<HTMLMetaElement>('meta[name="robots"]')
  robots?.setAttribute('content', route.meta.noIndex ? 'noindex,nofollow' : 'index,follow,max-image-preview:large')
})

export default router
