<template>
  <div>
    <!-- Page Header -->
    <div class="mb-8">
      <h1 class="text-3xl font-bold text-gray-900 mb-3">趋势分析</h1>
      <p class="text-lg text-gray-600">
        探索多维度的项目趋势变化，包括领域、用户、技术栈、AI占比等趋势图表
      </p>
    </div>
    
    <!-- Time Period Selector -->
    <div class="card mb-8">
      <div class="p-4">
        <div class="flex flex-wrap items-center gap-4">
          <label class="text-gray-700 font-medium">时间周期：</label>
          <div class="flex rounded-md overflow-hidden border border-gray-300">
            <button 
              v-for="period in timePeriods" 
              :key="period.value"
              @click="selectTimePeriod(period.value)"
              :class="[
                'px-4 py-2 text-sm focus:outline-none',
                selectedTimePeriod === period.value 
                  ? 'bg-primary-600 text-white' 
                  : 'bg-white text-gray-700 hover:bg-gray-100'
              ]"
            >
              {{ period.label }}
            </button>
          </div>
          
          <div class="ml-auto">
            <select 
              v-model="selectedView"
              class="bg-white border border-gray-300 rounded-md py-2 pl-3 pr-10 text-gray-700 focus:outline-none focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="all">全部图表</option>
              <option value="domain">按领域</option>
              <option value="tech">按技术栈</option>
              <option value="user">按用户群体</option>
              <option value="ai">按AI占比</option>
            </select>
          </div>
        </div>
      </div>
    </div>
    
    <!-- Loading State -->
    <div v-if="loading" class="py-20 text-center">
      <div class="text-primary-600 mb-4">
        <svg class="animate-spin h-10 w-10 mx-auto" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
          <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
          <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
        </svg>
      </div>
      <p class="text-gray-600">正在加载数据...</p>
    </div>
    
    <div v-else>
      <!-- Main Trend Chart -->
      <div class="mb-8">
        <div class="card">
          <div class="p-6">
            <h2 class="section-title">项目总体趋势</h2>
            <div class="h-80">
              <LineChart 
                title=""
                :data="monthlyData"
              />
            </div>
          </div>
        </div>
      </div>
      
      <!-- Domain Trends -->
      <div v-if="selectedView === 'all' || selectedView === 'domain'" class="mb-8">
        <h2 class="section-title">领域趋势</h2>
        <div class="card">
          <div class="p-6">
            <LineChart 
              title="" 
              :data="domainMonthlyData"
            />
            <div class="mt-4 grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-4">
              <div 
                v-for="(domain, index) in topDomains" 
                :key="index"
                class="flex items-center text-sm"
              >
                <span 
                  class="inline-block w-3 h-3 mr-2 rounded-full" 
                  :style="{ backgroundColor: domainColors[index] }"
                ></span>
                <span class="truncate">{{ domain }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      <!-- Technology Stack Trends -->
      <div v-if="selectedView === 'all' || selectedView === 'tech'" class="mb-8">
        <h2 class="section-title">技术栈趋势</h2>
        <div class="card">
          <div class="p-6">
            <LineChart 
              title="" 
              :data="techStackMonthlyData"
            />
          </div>
        </div>
      </div>
      
      <!-- User Group Trends -->
      <div v-if="selectedView === 'all' || selectedView === 'user'" class="mb-8">
        <h2 class="section-title">用户群体趋势</h2>
        <div class="card">
          <div class="p-6">
            <LineChart 
              title="" 
              :data="userMonthlyData"
            />
          </div>
        </div>
      </div>
      
      <!-- AI Percentage Trends -->
      <div v-if="selectedView === 'all' || selectedView === 'ai'" class="mb-8">
        <h2 class="section-title">AI 项目占比趋势</h2>
        <div class="card">
          <div class="p-6">
            <StackedBarChart 
              title="" 
              :data="aiMonthlyData"
            />
          </div>
        </div>
      </div>
      
      <!-- Trend Insights -->
      <div class="card mb-8">
        <div class="p-6">
          <h2 class="section-title">趋势洞察</h2>
          <div class="prose max-w-none">
            <p class="mb-4">
              基于近期数据分析，我们观察到以下主要趋势：
            </p>
            
            <ul class="space-y-2 text-gray-700">
              <li class="flex items-start">
                <span class="inline-block w-2 h-2 rounded-full bg-primary-500 mt-2 mr-2"></span>
                <span>生活服务类项目持续占据主导地位，占比达到40%</span>
              </li>
              <li class="flex items-start">
                <span class="inline-block w-2 h-2 rounded-full bg-primary-500 mt-2 mr-2"></span>
                <span>Python是最流行的技术栈选择，占项目总数的19.18%</span>
              </li>
              <li class="flex items-start">
                <span class="inline-block w-2 h-2 rounded-full bg-primary-500 mt-2 mr-2"></span>
                <span>AI相关技术在独立开发者项目中占比超过70%，表明AI技术正在迅速融入独立开发者生态</span>
              </li>
              <li class="flex items-start">
                <span class="inline-block w-2 h-2 rounded-full bg-primary-500 mt-2 mr-2"></span>
                <span>内容创作者、学生和电商商家是主要的目标用户群体，暗示了这些领域存在明显的市场机会</span>
              </li>
            </ul>
          </div>
        </div>
      </div>
      
      <!-- Advertisement Area -->
      <div class="bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg p-6">
        <div class="flex flex-col md:flex-row items-center">
          <div class="md:w-2/3 mb-4 md:mb-0 md:mr-6">
            <h3 class="text-xl font-semibold text-gray-800 mb-2">需要定制化的趋势报告？</h3>
            <p class="text-gray-600">
              我们可以根据您的需求提供更深入的趋势分析和前景预测，帮助您把握市场机会。
            </p>
          </div>
          <div class="flex gap-4">
            <button class="btn btn-primary">联系我们</button>
            <button class="btn bg-white border border-gray-300 text-gray-700 hover:bg-gray-50">了解更多</button>
          </div>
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
  name: 'TrendsPage',
  components: {
    LineChart,
    StackedBarChart
  },
  data() {
    return {
      loading: true,
      selectedTimePeriod: 'month',
      selectedView: 'all',
      timePeriods: [
        { label: '月度', value: 'month' },
        { label: '季度', value: 'quarter' },
        { label: '年度', value: 'year' }
      ],
      monthlyData: [],
      domainMonthlyData: [],
      techStackMonthlyData: [],
      userMonthlyData: [],
      aiMonthlyData: [],
      topDomains: ['生活服务', '未知', '内容创作', '教育学习', '科技', '编程工具', '视频音频'],
      domainColors: [
        '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6',
        '#EC4899', '#F97316'
      ]
    }
  },
  async mounted() {
    await this.fetchTrendData();
  },
  methods: {
    async fetchTrendData() {
      this.loading = true;
      try {
        const data = await api.getTrendsData(this.selectedTimePeriod);
        this.monthlyData = data.monthlyData;
        this.domainMonthlyData = data.domainMonthlyData;
        this.techStackMonthlyData = data.techStackMonthlyData;
        this.userMonthlyData = data.userMonthlyData;
        this.aiMonthlyData = data.aiMonthlyData;
      } catch (error) {
        console.error('Failed to load trend data:', error);
      } finally {
        this.loading = false;
      }
    },
    async selectTimePeriod(period) {
      if (this.selectedTimePeriod !== period) {
        this.selectedTimePeriod = period;
        await this.fetchTrendData();
      }
    }
  }
}
</script> 