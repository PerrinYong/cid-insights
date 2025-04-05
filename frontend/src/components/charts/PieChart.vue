<template>
  <div class="card h-full">
    <div class="p-4">
      <h3 class="text-lg font-semibold text-gray-800 mb-2">{{ title }}</h3>
      <div class="relative h-64">
        <Pie
          v-if="loaded"
          :data="chartData"
          :options="chartOptions"
        />
        <div v-else class="absolute inset-0 flex items-center justify-center text-gray-400">
          加载中...
        </div>
      </div>
      <div v-if="showLegend" class="mt-4 grid grid-cols-2 gap-2">
        <div 
          v-for="(item, index) in chartData.labels" 
          :key="index"
          class="flex items-center text-sm"
        >
          <span 
            class="inline-block w-3 h-3 mr-2 rounded-full" 
            :style="{ backgroundColor: chartData.datasets[0].backgroundColor[index] }"
          ></span>
          <span class="truncate">{{ item }} ({{ chartData.datasets[0].data[index] }})</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { Pie } from 'vue-chartjs'
import { Chart as ChartJS, ArcElement, Tooltip, Legend, Title } from 'chart.js'

ChartJS.register(ArcElement, Tooltip, Legend, Title)

export default {
  name: 'PieChart',
  components: {
    Pie
  },
  props: {
    title: {
      type: String,
      required: true
    },
    data: {
      type: Array,
      required: true
    },
    showLegend: {
      type: Boolean,
      default: true
    }
  },
  data() {
    return {
      loaded: false,
      chartOptions: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: false
          },
          tooltip: {
            callbacks: {
              label: function(context) {
                return `${context.label}: ${context.raw} (${context.parsed}%)`;
              }
            }
          }
        }
      }
    }
  },
  computed: {
    chartData() {
      const labels = this.data.map(item => item.name);
      const values = this.data.map(item => item.count);
      const colors = this.generateColors(labels.length);
      
      return {
        labels,
        datasets: [
          {
            data: values,
            backgroundColor: colors,
            borderWidth: 1
          }
        ]
      }
    }
  },
  mounted() {
    this.loaded = true;
  },
  methods: {
    generateColors(count) {
      const colors = [
        '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6',
        '#EC4899', '#F97316', '#06B6D4', '#84CC16', '#6366F1',
        '#0891B2', '#0D9488', '#9333EA', '#DB2777', '#D97706',
        '#D946EF', '#F43F5E', '#8B5CF6', '#4F46E5', '#2563EB'
      ];
      
      if (count <= colors.length) {
        return colors.slice(0, count);
      }
      
      // If we need more colors than available, repeat them
      const result = [];
      for (let i = 0; i < count; i++) {
        result.push(colors[i % colors.length]);
      }
      
      return result;
    }
  }
}
</script> 