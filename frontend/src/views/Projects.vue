<template>
  <div>
    <!-- Page Header -->
    <div class="mb-8">
      <h1 class="text-3xl font-bold text-gray-900 mb-3">项目列表</h1>
      <p class="text-lg text-gray-600">
        浏览所有经过分析的中国独立开发者项目，了解他们的功能、技术栈与需求来源
      </p>
    </div>
    
    <!-- Search and Filter Section -->
    <div class="card mb-8">
      <div class="p-4">
        <div class="flex flex-col md:flex-row gap-4">
          <div class="flex-1">
            <div class="relative">
              <input 
                v-model="searchQuery"
                type="text" 
                placeholder="搜索项目名称或描述..." 
                class="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
              />
              <div class="absolute left-3 top-2.5 text-gray-400">
                <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
              </div>
            </div>
          </div>
          
          <div class="flex gap-4">
            <select 
              v-model="domainFilter"
              class="bg-white border border-gray-300 rounded-md py-2 pl-3 pr-10 text-gray-700 focus:outline-none focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="">所有领域</option>
              <option v-for="domain in domainOptions" :key="domain" :value="domain">{{ domain }}</option>
            </select>
            
            <select 
              v-model="techFilter"
              class="bg-white border border-gray-300 rounded-md py-2 pl-3 pr-10 text-gray-700 focus:outline-none focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="">所有技术栈</option>
              <option v-for="tech in techOptions" :key="tech" :value="tech">{{ tech }}</option>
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
      <p class="text-gray-600">正在加载项目数据...</p>
    </div>
    
    <div v-else>
      <!-- Projects List -->
      <div class="mb-6">
        <div class="flex justify-between items-center mb-4">
          <h2 class="section-title">已分析项目 ({{ filteredProjects.length }})</h2>
          <div class="flex items-center gap-4">
            <label class="text-sm text-gray-600">排序方式：</label>
            <select 
              v-model="sortOption"
              class="text-sm bg-white border border-gray-300 rounded-md py-1 pl-2 pr-8 text-gray-700 focus:outline-none focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="date-desc">最新添加</option>
              <option value="date-asc">最早添加</option>
              <option value="name-asc">名称 A-Z</option>
              <option value="name-desc">名称 Z-A</option>
            </select>
          </div>
        </div>
        
        <div class="space-y-6">
          <div 
            v-for="project in paginatedProjects" 
            :key="project.id"
            class="card flex flex-col md:flex-row"
          >
            <div class="p-6 flex-1">
              <div class="flex items-center mb-2">
                <h3 class="text-xl font-semibold text-gray-900">{{ project.name }}</h3>
                <span class="ml-3 px-2 py-1 text-xs rounded-full bg-gray-100 text-gray-800">
                  {{ project.domain || '未分类' }}
                </span>
                <span class="ml-auto text-sm text-gray-500">{{ project.date }}</span>
              </div>
              
              <p class="text-gray-700 mb-4">{{ project.description }}</p>
              
              <div class="mb-4">
                <div class="grid grid-cols-1 md:grid-cols-2 gap-x-4 gap-y-2">
                  <div class="flex items-center text-sm">
                    <span class="w-24 text-gray-500">作者：</span>
                    <span class="text-gray-900">{{ project.author }}</span>
                  </div>
                  <div class="flex items-center text-sm">
                    <span class="w-24 text-gray-500">位置：</span>
                    <span class="text-gray-900">{{ project.location || '未知' }}</span>
                  </div>
                  <div class="flex items-center text-sm">
                    <span class="w-24 text-gray-500">目标用户：</span>
                    <span class="text-gray-900">{{ project.user || '未定义' }}</span>
                  </div>
                  <div class="flex items-center text-sm">
                    <span class="w-24 text-gray-500">使用场景：</span>
                    <span class="text-gray-900">{{ project.scenario || '未定义' }}</span>
                  </div>
                </div>
              </div>
              
              <div class="mb-4">
                <div class="flex flex-wrap gap-2">
                  <span
                    v-for="(tech, index) in project.techStackArray"
                    :key="index"
                    class="inline-block px-2 py-1 text-xs rounded-full bg-primary-100 text-primary-800"
                  >
                    {{ tech.trim() }}
                  </span>
                </div>
              </div>
              
              <div class="flex flex-wrap gap-3">
                <a 
                  v-if="project.link" 
                  :href="project.link" 
                  target="_blank"
                  class="inline-flex items-center text-sm text-primary-600 hover:text-primary-800"
                >
                  <span>访问项目</span>
                  <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4 ml-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                  </svg>
                </a>
                
                <a 
                  v-if="project.github"
                  :href="project.github" 
                  target="_blank"
                  class="inline-flex items-center text-sm text-gray-600 hover:text-gray-900"
                >
                  <span>GitHub</span>
                  <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4 ml-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                  </svg>
                </a>
              </div>
            </div>
          </div>
        </div>
        
        <!-- Pagination -->
        <div v-if="totalPages > 1" class="flex justify-center mt-8">
          <nav class="flex items-center space-x-2">
            <button 
              @click="currentPage = Math.max(1, currentPage - 1)"
              :disabled="currentPage === 1"
              :class="[
                'px-3 py-1 rounded border',
                currentPage === 1 
                  ? 'text-gray-400 border-gray-200 cursor-not-allowed' 
                  : 'text-gray-700 border-gray-300 hover:bg-gray-50'
              ]"
            >
              上一页
            </button>
            
            <button 
              v-for="page in paginationRange" 
              :key="page"
              @click="currentPage = page"
              :class="[
                'px-3 py-1 rounded border',
                currentPage === page 
                  ? 'bg-primary-600 text-white border-primary-600' 
                  : 'text-gray-700 border-gray-300 hover:bg-gray-50'
              ]"
            >
              {{ page }}
            </button>
            
            <button 
              @click="currentPage = Math.min(totalPages, currentPage + 1)"
              :disabled="currentPage === totalPages"
              :class="[
                'px-3 py-1 rounded border',
                currentPage === totalPages 
                  ? 'text-gray-400 border-gray-200 cursor-not-allowed' 
                  : 'text-gray-700 border-gray-300 hover:bg-gray-50'
              ]"
            >
              下一页
            </button>
          </nav>
        </div>
        
        <div v-if="filteredProjects.length === 0" class="text-center py-12">
          <div class="text-gray-400 mb-2">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-12 w-12 mx-auto" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <h3 class="text-lg font-medium text-gray-900">未找到匹配项目</h3>
          <p class="text-gray-600">尝试调整您的筛选条件或搜索关键词</p>
        </div>
      </div>
      
      <!-- Advertisement Area -->
      <div class="bg-gradient-to-r from-green-50 to-blue-50 rounded-lg p-6">
        <div class="flex flex-col md:flex-row items-center">
          <div class="mb-4 md:mb-0 md:mr-6 flex-1">
            <h3 class="text-xl font-semibold text-gray-800 mb-2">想要免费分析您的项目？</h3>
            <p class="text-gray-600">
              我们提供免费的项目分析服务，帮助您了解项目的市场定位和技术优势。
            </p>
          </div>
          <div>
            <button class="btn btn-primary">提交项目</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import api from '@/services/api'

export default {
  name: 'ProjectsPage',
  data() {
    return {
      loading: true,
      projects: [],
      searchQuery: '',
      domainFilter: '',
      techFilter: '',
      sortOption: 'date-desc',
      currentPage: 1,
      itemsPerPage: 5,
      domainOptions: ['生活服务', '教育学习', '内容创作', '编程工具', '科技', '视频音频', '未知'],
      techOptions: ['Python', 'JavaScript', 'Vue', 'OpenCV', 'GPT-4', 'Stable Diffusion', 'OCR', 'Tauri', 'AI']
    }
  },
  computed: {
    filteredProjects() {
      let result = [...this.projects];
      
      // Apply search filter
      if (this.searchQuery) {
        const query = this.searchQuery.toLowerCase();
        result = result.filter(project => 
          project.name.toLowerCase().includes(query) || 
          project.description.toLowerCase().includes(query)
        );
      }
      
      // Apply domain filter
      if (this.domainFilter) {
        result = result.filter(project => 
          project.domain === this.domainFilter
        );
      }
      
      // Apply tech stack filter
      if (this.techFilter) {
        result = result.filter(project => 
          project.tech_stack && project.tech_stack.includes(this.techFilter)
        );
      }
      
      // Apply sorting
      switch (this.sortOption) {
        case 'date-desc':
          result.sort((a, b) => new Date(b.date) - new Date(a.date));
          break;
        case 'date-asc':
          result.sort((a, b) => new Date(a.date) - new Date(b.date));
          break;
        case 'name-asc':
          result.sort((a, b) => a.name.localeCompare(b.name));
          break;
        case 'name-desc':
          result.sort((a, b) => b.name.localeCompare(a.name));
          break;
      }
      
      return result;
    },
    totalPages() {
      return Math.ceil(this.filteredProjects.length / this.itemsPerPage);
    },
    paginatedProjects() {
      const start = (this.currentPage - 1) * this.itemsPerPage;
      const end = start + this.itemsPerPage;
      
      return this.filteredProjects.slice(start, end).map(project => ({
        ...project,
        techStackArray: project.tech_stack ? project.tech_stack.split('|') : []
      }));
    },
    paginationRange() {
      const range = [];
      const maxPagesToShow = 5;
      
      if (this.totalPages <= maxPagesToShow) {
        // Show all pages
        for (let i = 1; i <= this.totalPages; i++) {
          range.push(i);
        }
      } else {
        // Always show first page
        range.push(1);
        
        const leftSide = Math.floor(maxPagesToShow / 2);
        const rightSide = maxPagesToShow - leftSide - 1;
        
        // If current page is close to the beginning
        if (this.currentPage <= leftSide + 1) {
          for (let i = 2; i <= maxPagesToShow - 1; i++) {
            range.push(i);
          }
          range.push('...');
        } 
        // If current page is close to the end
        else if (this.currentPage >= this.totalPages - rightSide) {
          range.push('...');
          for (let i = this.totalPages - maxPagesToShow + 2; i < this.totalPages; i++) {
            range.push(i);
          }
        } 
        // If current page is in the middle
        else {
          range.push('...');
          for (let i = this.currentPage - 1; i <= this.currentPage + 1; i++) {
            range.push(i);
          }
          range.push('...');
        }
        
        // Always show last page
        range.push(this.totalPages);
      }
      
      return range;
    }
  },
  async mounted() {
    try {
      // 实际项目中这里应该使用 API 请求获取数据
      // 由于无法直接读取 CSV，我们使用示例数据代替
      await this.fetchProjects();
    } catch (error) {
      console.error('Failed to load project data:', error);
    } finally {
      this.loading = false;
    }
  },
  methods: {
    async fetchProjects() {
      // 在实际项目中，这里应该从API获取数据
      // 由于无法直接使用API读取CSV，我们使用示例数据
      this.projects = [
        {
          id: 1,
          name: 'PhotoG V2',
          author: 'JasmineChzI',
          location: '深圳',
          date: '2025-04-04',
          description: '世界上第一个人工智能营销代理:从一张图片生成广告、视频和 SEO 内容 — 您的电子商务成功永远在线的团队',
          link: 'https://photog.art/',
          github: '',
          domain: '未知',
          scenario: '未知',
          tech_stack: '',
          user: '未知'
        },
        {
          id: 2,
          name: 'ReplayTact - Form Automation Tester',
          author: 'rukShen',
          location: '深圳',
          date: '2025-04-04',
          description: '自动化填写和测试网页表单的 Chrome 插件，支持动态数据生成和用户操作重放，提升测试效率和覆盖率',
          link: 'https://chromewebstore.google.com/detail/replaytact-form-automatio/ohkipcncfnmjoeneihmglaadloddopkg?authuser=0&hl=zh-CN',
          github: 'https://github.com/WtecHtec',
          domain: '生活服务',
          scenario: '营销宣传, 时间管理, 数据备份, 阅读辅助, 内容制作, 产品优化, 营销活动',
          tech_stack: 'Python | JavaScript | OCR | GPT-4',
          user: '普通用户 | 开发者 | 学生 | 电商商家 | 内容创作者 | 团队协作用户 | 设计师 | 营销人员'
        },
        {
          id: 3,
          name: 'javaguide',
          author: 'nogeek',
          location: '杭州',
          date: '2025-04-03',
          description: '「Java学习 + 面试指南」涵盖 Java 程序员、架构师需要掌握的核心知识',
          link: 'https://javaguide.net/',
          github: 'https://github.com/nogeek-cn',
          domain: '教育学习',
          scenario: '内容制作, 数据备份, 营销宣传, 隐私保护',
          tech_stack: 'Python | JavaScript | OCR | GPT-4 | Tauri | Vue | OpenCV | Stable Diffusion',
          user: '开发者, 学生, 电商商家, 内容创作者, 团队协作用户, 设计师'
        },
        {
          id: 4,
          name: 'chequewriting',
          author: 'nogeek',
          location: '杭州',
          date: '2025-04-03',
          description: '将金额转成大小写的工具站',
          link: 'https://chequewriting.com/',
          github: 'https://github.com/nogeek-cn',
          domain: '生活服务',
          scenario: '交易记录管理, 支票打印, 交易记录分类',
          tech_stack: 'OCR | Python | JavaScript | AI',
          user: '普通用户, 开发者, 学生, 电商商家, 内容创作者, 团队协作用户, 设计师, 营销人员'
        },
        {
          id: 5,
          name: 'acodenav',
          author: 'nogeek',
          location: '杭州',
          date: '2025-04-03',
          description: '只收集编程导航，程序员导航的导航站',
          link: 'https://acodenav.com',
          github: 'https://github.com/nogeek-cn',
          domain: '编程工具',
          scenario: '内容创作, 时间管理, 内容制作, 营销宣传, 编程开发',
          tech_stack: 'Python | Vue | OCR | Stable Diffusion',
          user: '开发者, 编程人员, 内容创作者'
        }
      ];
    }
  },
  watch: {
    filteredProjects() {
      // Reset to first page when filters change
      this.currentPage = 1;
    }
  }
}
</script> 