<template>
  <div class="card h-full">
    <div class="p-4">
      <h3 class="text-lg font-semibold text-gray-800 mb-2">{{ title }}</h3>
      <div class="relative h-64">
        <Line
          v-if="loaded"
          :data="chartData"
          :options="chartOptions"
        />
        <div v-else class="absolute inset-0 flex items-center justify-center text-gray-400">
          加载中...
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { Line } from 'vue-chartjs'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend
} from 'chart.js'

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend
)

export default {
  name: 'LineChart',
  components: {
    Line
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
    xKey: {
      type: String,
      default: 'month'
    },
    excludeKeys: {
      type: Array,
      default: () => []
    }
  },
  data() {
    return {
      loaded: false,
      chartOptions: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: 'index',
          intersect: false,
        },
        plugins: {
          legend: {
            position: 'bottom',
            labels: {
              boxWidth: 12,
              font: {
                size: 11
              }
            }
          },
          tooltip: {
            callbacks: {
              label: function(context) {
                return `${context.dataset.label}: ${context.parsed.y}`;
              }
            }
          }
        },
        scales: {
          y: {
            beginAtZero: true,
            ticks: {
              precision: 0
            }
          }
        }
      }
    }
  },
  computed: {
    chartData() {
      if (!this.data || !this.data.length) {
        return {
          labels: [],
          datasets: []
        }
      }
      
      const labels = this.data.map(item => item[this.xKey]);
      
      // Find all possible keys (excluding the xKey and excludeKeys)
      const allKeys = new Set();
      this.data.forEach(item => {
        Object.keys(item).forEach(key => {
          if (key !== this.xKey && !this.excludeKeys.includes(key)) {
            allKeys.add(key);
          }
        });
      });
      
      // Convert Set to Array
      const dataKeys = Array.from(allKeys);
      
      // Generate datasets for each key
      const colors = this.generateColors(dataKeys.length);
      const datasets = dataKeys.map((key, index) => {
        return {
          label: key,
          data: this.data.map(item => item[key] || 0),
          borderColor: colors[index],
          backgroundColor: this.hexToRgba(colors[index], 0.1),
          borderWidth: 2,
          pointBorderWidth: 1,
          pointRadius: 3,
          tension: 0.2
        }
      });
      
      return {
        labels,
        datasets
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
    },
    hexToRgba(hex, alpha) {
      const r = parseInt(hex.slice(1, 3), 16);
      const g = parseInt(hex.slice(3, 5), 16);
      const b = parseInt(hex.slice(5, 7), 16);
      
      return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }
  }
}
</script> 