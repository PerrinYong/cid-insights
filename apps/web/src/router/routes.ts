import type { RouteLocationGeneric, RouteRecordRaw } from 'vue-router'

import OverviewView from '@/views/OverviewView.vue'

const sectionBreadcrumbs = {
  projects: [{ label: '项目库', to: '/projects' }],
  analytics: [{ label: '数据与趋势', to: '/analytics' }],
  trends: [{ label: '数据与趋势', to: '/analytics' }, { label: '趋势分析', to: '/analytics/trends' }],
  relationships: [{ label: '数据与趋势', to: '/analytics' }, { label: '关系图谱', to: '/analytics/relationships' }],
  reports: [{ label: '分析报告', to: '/reports' }],
} as const

function redirectPreservingLocation(path: string) {
  return (route: RouteLocationGeneric) => ({ path, query: route.query, hash: route.hash })
}

export const routes: RouteRecordRaw[] = [
    { path: '/about', name: 'about', component: () => import('@/views/AboutView.vue') },
    { path: '/', name: 'overview', component: OverviewView, meta: { navSection: 'overview' } },
    { path: '/discover', redirect: (route) => ({ path: '/projects', query: { ...route.query, analysis: route.query.analysis ?? 'approved' }, hash: route.hash }) },
    { path: '/projects', name: 'projects', component: () => import('@/views/ProjectsView.vue'), meta: { navSection: 'projects' } },
    { path: '/projects/compare', name: 'compare', component: () => import('@/views/CompareView.vue'), meta: { navSection: 'projects' } },
    { path: '/projects/:id', name: 'project', component: () => import('@/views/ProjectView.vue'), meta: { navSection: 'projects', breadcrumbs: sectionBreadcrumbs.projects } },

    { path: '/analytics', name: 'analytics', component: () => import('@/views/InsightsView.vue'), meta: { navSection: 'analytics' } },
    { path: '/analytics/overview', name: 'analytics-overview', component: () => import('@/views/AnalyticsOverviewView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.analytics } },
    { path: '/analytics/monthly', name: 'analytics-monthly', component: () => import('@/views/MonthlyObservationView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.analytics } },
    { path: '/analytics/trends', name: 'trends', component: () => import('@/views/TrendsView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.analytics } },
    { path: '/analytics/trends/:insightId', name: 'signal-detail', component: () => import('@/views/SignalDetailView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.trends } },
    { path: '/analytics/relationships', name: 'relationships', component: () => import('@/views/LandscapeView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.analytics } },
    { path: '/analytics/relationships/associations', name: 'associations', component: () => import('@/views/AssociationsView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.relationships } },
    { path: '/analytics/relationships/:matrixId', name: 'matrix-detail', component: () => import('@/views/MatrixDetailView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.relationships } },

    { path: '/reports', name: 'reports', component: () => import('@/views/ReportsView.vue'), meta: { navSection: 'reports' } },
    { path: '/reports/:reportId', name: 'macro-report', component: () => import('@/views/MacroReportView.vue'), meta: { navSection: 'reports', breadcrumbs: sectionBreadcrumbs.reports } },

    { path: '/analytics/research/charts', name: 'chart-catalog', component: () => import('@/views/ChartCatalogView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.analytics } },
    { path: '/analytics/research/chart-datasets/:datasetId', name: 'chart-dataset', component: () => import('@/views/ChartDatasetView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.analytics } },
    { path: '/analytics/research/:collection', name: 'research-catalog', component: () => import('@/views/ResearchCatalogView.vue'), meta: { navSection: 'analytics', breadcrumbs: sectionBreadcrumbs.analytics } },

    { path: '/admin/login', name: 'admin-login', component: () => import('@/views/AdminLoginView.vue'), meta: { noIndex: true } },
    { path: '/admin/data-methodology', name: 'admin-methodology', component: () => import('@/views/MethodologyView.vue'), meta: { requiresAdmin: true, noIndex: true } },

    { path: '/insights', redirect: redirectPreservingLocation('/analytics') },
    { path: '/insights/trends', redirect: redirectPreservingLocation('/analytics/trends') },
    { path: '/insights/trends/:insightId', redirect: (route) => ({ path: `/analytics/trends/${String(route.params.insightId)}`, query: route.query, hash: route.hash }) },
    { path: '/insights/landscape', redirect: redirectPreservingLocation('/analytics/relationships') },
    { path: '/insights/landscape/associations', redirect: redirectPreservingLocation('/analytics/relationships/associations') },
    { path: '/insights/landscape/:matrixId', redirect: (route) => ({ path: `/analytics/relationships/${String(route.params.matrixId)}`, query: route.query, hash: route.hash }) },
    { path: '/insights/reports', redirect: redirectPreservingLocation('/reports') },
    { path: '/insights/reports/:reportId', redirect: (route) => ({ path: `/reports/${String(route.params.reportId)}`, query: route.query, hash: route.hash }) },
    { path: '/trends', redirect: redirectPreservingLocation('/analytics/trends') },
    { path: '/landscape', redirect: redirectPreservingLocation('/analytics/relationships') },
    { path: '/data/research/charts', redirect: redirectPreservingLocation('/analytics/research/charts') },
    { path: '/data/research/chart-datasets/:datasetId', redirect: (route) => ({ path: `/analytics/research/chart-datasets/${String(route.params.datasetId)}`, query: route.query, hash: route.hash }) },
    { path: '/data/research/:collection', redirect: (route) => ({ path: `/analytics/research/${String(route.params.collection)}`, query: route.query, hash: route.hash }) },
    { path: '/data', redirect: redirectPreservingLocation('/admin/login') },
    { path: '/methodology', redirect: redirectPreservingLocation('/admin/login') },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { noIndex: true } },
]
