import { createRouter, createWebHistory } from 'vue-router'

import OverviewView from '@/views/OverviewView.vue'

const defaultTitle = 'CID Insights · 中国独立开发者洞察'
const defaultDescription =
  '把中国独立开发者项目转化为可追踪、可比较、可用于行动的产品与技术洞察。'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'overview',
      component: OverviewView,
      meta: {
        title: defaultTitle,
        description: defaultDescription,
      },
    },
    {
      path: '/discover',
      redirect: (route) => ({
        path: '/projects',
        query: { ...route.query, analysis: route.query.analysis ?? 'approved' },
      }),
    },
    {
      path: '/projects',
      name: 'projects',
      component: () => import('@/views/ProjectsView.vue'),
      meta: {
        title: '独立开发项目浏览 · CID Insights',
        description: '搜索并组合筛选中国独立开发者项目、用户任务、产品形态与技术。',
      },
    },
    {
      path: '/projects/:id',
      name: 'project',
      component: () => import('@/views/ProjectView.vue'),
      meta: {
        title: '项目分析 · CID Insights',
        description: '查看项目解决的问题、产品机制、证据、推断与相似项目。',
      },
    },
    {
      path: '/insights',
      name: 'insights',
      component: () => import('@/views/InsightsView.vue'),
      meta: {
        title: '独立开发者生态洞察 · CID Insights',
        description: '从趋势、关系图谱和正式报告理解独立开发项目样本。',
      },
    },
    {
      path: '/insights/trends',
      name: 'trends',
      component: () => import('@/views/TrendsView.vue'),
      meta: {
        title: '项目收录趋势 · CID Insights',
        description: '比较不同收录窗口的项目数量、占比、语义变化与代表项目。',
      },
    },
    {
      path: '/insights/trends/:insightId',
      name: 'signal-detail',
      component: () => import('@/views/SignalDetailView.vue'),
      meta: {
        title: '趋势信号详情 · CID Insights',
        description: '查看趋势信号的两期比较、证据等级、代表项目和研究边界。',
      },
    },
    {
      path: '/insights/landscape',
      name: 'landscape',
      component: () => import('@/views/LandscapeView.vue'),
      meta: {
        title: '用户任务图谱 · CID Insights',
        description: '探索目标用户与 Job To Be Done 之间达到样本门槛的项目聚集。',
      },
    },
    {
      path: '/insights/landscape/associations',
      name: 'associations',
      component: () => import('@/views/AssociationsView.vue'),
      meta: {
        title: '项目关联规则 · CID Insights',
        description: '分页查看达到统计门槛的全部项目标签关联规则。',
      },
    },
    {
      path: '/insights/landscape/:matrixId',
      name: 'matrix-detail',
      component: () => import('@/views/MatrixDetailView.vue'),
      meta: {
        title: '关系矩阵详情 · CID Insights',
        description: '查看完整关系矩阵、单元格口径和代表项目。',
      },
    },
    {
      path: '/insights/reports',
      name: 'reports',
      component: () => import('@/views/ReportsView.vue'),
      meta: {
        title: '独立开发者项目观察 · CID Insights',
        description: '阅读由已审核项目分析与确定性指标组成的独立开发者项目观察。',
      },
    },
    {
      path: '/insights/reports/:reportId',
      name: 'macro-report',
      component: () => import('@/views/MacroReportView.vue'),
      meta: {
        title: '研究报告 · CID Insights',
        description: '阅读经过确定性校验的宏观研究报告及其类型化统计引用。',
      },
    },
    {
      path: '/data',
      name: 'methodology',
      component: () => import('@/views/MethodologyView.vue'),
      meta: {
        title: '数据与分析方法 · CID Insights',
        description: '了解数据来源、Agent 分析、证据约束、统计门槛与当前限制。',
      },
    },
    {
      path: '/data/research/charts',
      name: 'chart-catalog',
      component: () => import('@/views/ChartCatalogView.vue'),
      meta: {
        title: '研究图表目录 · CID Insights',
        description: '查看完整研究图表及其数据表替代路径。',
      },
    },
    {
      path: '/data/research/chart-datasets/:datasetId',
      name: 'chart-dataset',
      component: () => import('@/views/ChartDatasetView.vue'),
      meta: {
        title: '完整图表数据 · CID Insights',
        description: '按页查看研究图表的完整确定性数据集。',
      },
    },
    {
      path: '/data/research/:collection',
      name: 'research-catalog',
      component: () => import('@/views/ResearchCatalogView.vue'),
      meta: {
        title: '完整研究目录 · CID Insights',
        description: '按页查看指标、总体、观测、比较、趋势与滚动窗口。',
      },
    },
    { path: '/trends', redirect: (route) => ({ path: '/insights/trends', query: route.query }) },
    {
      path: '/landscape',
      redirect: (route) => ({ path: '/insights/landscape', query: route.query }),
    },
    { path: '/reports', redirect: (route) => ({ path: '/insights/reports', query: route.query }) },
    { path: '/methodology', redirect: (route) => ({ path: '/data', query: route.query }) },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.afterEach((route) => {
  document.title =
    typeof route.meta.title === 'string' ? route.meta.title : defaultTitle
  const description = document.querySelector<HTMLMetaElement>(
    'meta[name="description"]',
  )
  description?.setAttribute(
    'content',
    typeof route.meta.description === 'string'
      ? route.meta.description
      : defaultDescription,
  )
})

export default router
