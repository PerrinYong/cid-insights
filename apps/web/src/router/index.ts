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
      name: 'discover',
      component: () => import('@/views/DiscoverView.vue'),
      meta: {
        title: '发现值得关注的独立产品 · CID Insights',
        description: '浏览经过证据审查的新增项目、产品机制与可借鉴设计。',
      },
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
      path: '/trends',
      name: 'trends',
      component: () => import('@/views/TrendsView.vue'),
      meta: {
        title: '项目收录趋势 · CID Insights',
        description: '比较不同收录窗口的项目数量、占比、语义变化与代表项目。',
      },
    },
    {
      path: '/landscape',
      name: 'landscape',
      component: () => import('@/views/LandscapeView.vue'),
      meta: {
        title: '用户任务图谱 · CID Insights',
        description: '探索目标用户与 Job To Be Done 之间达到样本门槛的项目聚集。',
      },
    },
    {
      path: '/reports',
      name: 'reports',
      component: () => import('@/views/ReportsView.vue'),
      meta: {
        title: '独立开发者项目观察 · CID Insights',
        description: '阅读由已审核项目分析与确定性指标组成的独立开发者项目观察。',
      },
    },
    {
      path: '/methodology',
      name: 'methodology',
      component: () => import('@/views/MethodologyView.vue'),
      meta: {
        title: '数据与分析方法 · CID Insights',
        description: '了解数据来源、Agent 分析、证据约束、统计门槛与当前限制。',
      },
    },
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
