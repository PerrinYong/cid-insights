<template>
  <nav class="bg-white shadow-sm">
    <div class="container mx-auto px-4">
      <div class="flex justify-between items-center py-4">
        <div class="flex items-center">
          <router-link to="/" class="flex items-center">
            <span class="text-xl font-bold text-primary-600">中国独立开发者洞察</span>
          </router-link>
        </div>
        
        <div class="hidden md:flex space-x-8">
          <router-link 
            v-for="item in navItems" 
            :key="item.path" 
            :to="item.path"
            class="text-gray-700 hover:text-primary-600 transition-colors"
            active-class="text-primary-600 font-medium"
          >
            {{ item.title }}
          </router-link>
        </div>
        
        <div class="md:hidden">
          <button @click="isMenuOpen = !isMenuOpen" class="text-gray-500 hover:text-primary-600">
            <svg v-if="!isMenuOpen" class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"></path>
            </svg>
            <svg v-else class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
            </svg>
          </button>
        </div>
      </div>
      
      <!-- Mobile Menu -->
      <div v-if="isMenuOpen" class="md:hidden py-4">
        <div class="flex flex-col space-y-4">
          <router-link 
            v-for="item in navItems" 
            :key="item.path" 
            :to="item.path"
            class="text-gray-700 hover:text-primary-600 transition-colors"
            active-class="text-primary-600 font-medium"
            @click="isMenuOpen = false"
          >
            {{ item.title }}
          </router-link>
        </div>
      </div>
    </div>
  </nav>
</template>

<script>
export default {
  name: 'Navbar',
  data() {
    return {
      isMenuOpen: false,
      navItems: [
        { title: '首页概览', path: '/' },
        { title: '标签分布', path: '/tags' },
        { title: '趋势分析', path: '/trends' },
        { title: '项目列表', path: '/projects' }
      ]
    }
  }
}
</script> 