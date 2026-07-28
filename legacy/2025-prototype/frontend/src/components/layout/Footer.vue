<template>
  <footer class="bg-gray-100 py-8 mt-12">
    <div class="container mx-auto px-4">
      <div class="flex flex-col md:flex-row justify-between">
        <div class="mb-6 md:mb-0">
          <h3 class="text-lg font-semibold text-gray-800 mb-2">中国独立开发者洞察</h3>
          <p class="text-gray-600">为独立开发者提供项目趋势、需求来源和技术栈分析</p>
        </div>
        
        <div class="md:w-1/3">
          <div class="bg-white p-4 rounded-lg shadow-sm">
            <h4 class="text-primary-600 font-medium mb-2">支持我们</h4>
            <p class="text-gray-700 text-sm mb-3">
              如果您觉得这个项目对您有帮助，可以通过以下方式支持我们继续开发
            </p>
            <div class="flex space-x-4 mb-3">
              <button class="btn btn-primary text-sm">
                <span>赞助项目</span>
              </button>
              <button class="btn bg-gray-200 hover:bg-gray-300 text-gray-800 text-sm">
                <span>GitHub Star</span>
              </button>
            </div>
            <div class="text-xs text-gray-500">您的支持是我们前进的动力</div>
          </div>
        </div>
      </div>
      
      <div class="border-t border-gray-200 mt-8 pt-6">
        <div class="text-center text-gray-500 text-sm">
          <p>
            基于 <a href="https://github.com/1c7/chinese-independent-developer" class="text-primary-600 hover:underline" target="_blank">chinese-independent-developer</a> 项目开发
          </p>
          <p class="mt-2">© {{ new Date().getFullYear() }} Chinese Independent Developer Insights. All rights reserved.</p>
        </div>
      </div>
    </div>
  </footer>
</template>

<script>
export default {
  name: 'Footer'
}
</script> 