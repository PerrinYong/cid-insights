<template>
  <div>
    <!-- Page Header -->
    <div class="mb-8">
      <h1 class="text-3xl font-bold text-gray-900 mb-3">标签分布</h1>
      <p class="text-lg text-gray-600">
        了解独立开发者项目在各个维度的分布情况，包括项目领域、目标用户、使用场景、技术栈等
      </p>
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
      <!-- Tag Distribution Pie Charts -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-8 mb-8">
        <PieChart 
          title="项目领域分布" 
          :data="domainData" 
        />
        <PieChart 
          title="目标用户分布" 
          :data="userData" 
        />
        <PieChart 
          title="使用场景分布" 
          :data="scenarioData" 
        />
        <PieChart 
          title="技术栈分布" 
          :data="techStackData" 
        />
      </div>
      
      <!-- Representative Project Section -->
      <div class="mb-8">
        <h2 class="section-title">代表项目</h2>
        
        <div class="space-y-6">
          <div v-for="(category, index) in representativeProjects" :key="index">
            <h3 class="text-xl font-semibold text-gray-800 mb-3">{{ category.title }}</h3>
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              <div 
                v-for="project in category.projects" 
                :key="project.id"
                class="card"
              >
                <div class="p-4">
                  <div class="flex items-center mb-2">
                    <h4 class="font-medium text-lg text-gray-900">{{ project.name }}</h4>
                    <span class="ml-auto text-sm text-gray-500">{{ project.author }}</span>
                  </div>
                  <p class="text-gray-600 text-sm mb-3">{{ project.description }}</p>
                  <div class="flex flex-wrap gap-2">
                    <span 
                      v-for="(tag, tagIndex) in project.tags" 
                      :key="tagIndex"
                      class="inline-block px-2 py-1 text-xs rounded-full bg-primary-100 text-primary-800"
                    >
                      {{ tag }}
                    </span>
                  </div>
                  <div class="mt-4">
                    <a 
                      :href="project.link" 
                      target="_blank"
                      class="text-sm text-primary-600 hover:text-primary-800"
                    >
                      访问项目 →
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      <!-- Sponsor Area -->
      <div class="bg-gradient-to-r from-indigo-50 to-blue-50 rounded-lg p-6">
        <div class="flex flex-col md:flex-row items-center">
          <div class="mb-4 md:mb-0 md:mr-6 flex-1">
            <h3 class="text-xl font-semibold text-gray-800 mb-2">想要推荐您的项目？</h3>
            <p class="text-gray-600">
              赞助我们并获得项目推荐位置，让更多开发者看到您的创新。
            </p>
          </div>
          <div>
            <button class="btn btn-primary">成为赞助商</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import PieChart from '@/components/charts/PieChart.vue'
import api from '@/services/api'

export default {
  name: 'TagsPage',
  components: {
    PieChart
  },
  data() {
    return {
      loading: true,
      domainData: [],
      userData: [],
      scenarioData: [],
      techStackData: [],
      representativeProjects: [
        {
          title: '热门领域',
          projects: [
            {
              id: 1,
              name: 'PhotoG V2',
              author: 'JasmineChzI',
              description: '世界上第一个人工智能营销代理:从一张图片生成广告、视频和 SEO 内容',
              tags: ['生活服务', 'AI', '营销宣传'],
              link: 'https://photog.art/'
            },
            {
              id: 7,
              name: 'PNG贴纸切割器',
              author: 'Leochens',
              description: '贴纸素材不规整，它来帮你自动切割成单个的，省时又省力！',
              tags: ['生活服务', 'OpenCV', '内容创作'],
              link: 'https://tools.xiaotie.top/sticker-crop.html'
            },
            {
              id: 13,
              name: 'Aiverything',
              author: 'XuanXu',
              description: '本地文件搜索。结合 GPU 并行计算、智能索引和优化排序算法，提供更快、更精准的本地文件搜索体验。',
              tags: ['生活服务', 'GPU', 'AI'],
              link: 'https://aiverything.me/'
            }
          ]
        },
        {
          title: '热门技术栈',
          projects: [
            {
              id: 3,
              name: 'javaguide',
              author: 'nogeek',
              description: '「Java学习 + 面试指南」涵盖 Java 程序员、架构师需要掌握的核心知识',
              tags: ['教育学习', 'Python', 'JavaScript'],
              link: 'https://javaguide.net/'
            },
            {
              id: 15,
              name: '4oimage',
              author: 'jess',
              description: '文生图网站，基于 Gemini 和 GPT4o',
              tags: ['科技', 'GPT-4', 'Stable Diffusion'],
              link: 'https://4o-image.com/'
            },
            {
              id: 16,
              name: '精准截图',
              author: 'zhushen',
              description: '智能精准截图工具（更懂内容创作者）',
              tags: ['视频音频', 'OpenCV', 'GPT-4'],
              link: 'https://puzzledu.com/shot'
            }
          ]
        }
      ]
    }
  },
  async mounted() {
    try {
      const data = await api.getTagsData();
      this.domainData = data.domainData;
      this.userData = data.userData;
      this.scenarioData = data.scenarioData;
      this.techStackData = data.techStackData;
    } catch (error) {
      console.error('Failed to load tag data:', error);
    } finally {
      this.loading = false;
    }
  }
}
</script> 