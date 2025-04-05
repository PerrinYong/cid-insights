<template>
  <div>
    <!-- Page Header -->
    <div class="mb-8">
      <h1 class="text-3xl font-bold text-gray-900 mb-3">中国独立开发者洞察</h1>
      <p class="text-lg text-gray-600">
        深入分析中国独立开发者的项目、需求来源、功能、问题以及技术栈，提供行业洞察与趋势分析
      </p>
    </div>
    
    <!-- Project Introduction -->
    <div class="card mb-8">
      <div class="p-6">
        <h2 class="section-title">项目介绍</h2>
        <div class="prose max-w-none">
          <p class="mb-4">
            本项目基于GitHub开源项目 <a href="https://github.com/1c7/chinese-independent-developer" class="text-primary-600 hover:underline" target="_blank">chinese-independent-developer</a> 数据，
            通过AI技术对中国独立开发者的项目进行分析，了解他们的需求来源、实现的功能、解决的问题和采用的技术栈。
          </p>
          <p>
            通过这个平台，开发者可以跟进前沿技术、洞察市场需求，为创新创造提供启发，推动独立开发者生态的繁荣发展。
          </p>
        </div>
      </div>
    </div>
    
    <!-- Recent Trends -->
    <div class="mb-8">
      <h2 class="section-title">最近月趋势</h2>
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <LineChart 
          title="月度项目趋势" 
          :data="monthlyData"
        />
        <StackedBarChart 
          title="AI 项目占比" 
          :data="aiMonthlyData"
        />
      </div>
    </div>
    
    <!-- Key Insights -->
    <div class="card mb-8">
      <div class="p-6">
        <h2 class="section-title">关键洞察</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <div v-for="(stat, index) in keyStats" :key="index" class="bg-gray-50 p-4 rounded-lg text-center">
            <div class="text-3xl font-bold text-primary-600 mb-2">{{ stat.value }}</div>
            <div class="text-gray-700">{{ stat.label }}</div>
          </div>
        </div>
      </div>
    </div>
    
    <!-- Advertisement Area -->
    <div class="bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg p-6 mb-8">
      <div class="flex flex-col md:flex-row items-center">
        <div class="mb-4 md:mb-0 md:mr-6 flex-1">
          <h3 class="text-xl font-semibold text-gray-800 mb-2">寻找开发合作伙伴？</h3>
          <p class="text-gray-600">
            通过我们的平台找到优秀的独立开发者，了解他们的技术栈和项目经验。
          </p>
        </div>
        <div>
          <button class="btn btn-primary">联系我们</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import LineChart from '@/components/charts/LineChart.vue'
import StackedBarChart from '@/components/charts/StackedBarChart.vue'
import api from '@/services/api'

export default {
  name: 'HomePage',
  components: {
    LineChart,
    StackedBarChart
  },
  data() {
    return {
      loading: true,
      monthlyData: [],
      aiMonthlyData: [],
      keyStats: [
        { label: '已分析项目', value: '25+' },
        { label: '领域分类', value: '7' },
        { label: '技术栈', value: '15+' },
        { label: 'AI项目占比', value: '72%' }
      ]
    }
  },
  async mounted() {
    try {
      const data = await api.getHomeData();
      this.monthlyData = data.monthlyData;
      this.aiMonthlyData = data.aiMonthlyData;
    } catch (error) {
      console.error('Failed to load home data:', error);
    } finally {
      this.loading = false;
    }
  }
}
</script> 