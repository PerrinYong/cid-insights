<template>
  <div class="card h-full">
    <div class="p-4">
      <h3 class="text-lg font-semibold text-gray-800 mb-2">{{ title }}</h3>
      <div class="relative h-64">
        <Bar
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
import { Bar } from 'vue-chartjs'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
} from 'chart.js'

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
)

export default {
  name: 'StackedBarChart',
  components: {
    Bar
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
    valueKeys: {
      type: Array,
      default: () => ['ai_count', 'other_count']
    },
    valueLabels: {
      type: Array,
      default: () => ['AI项目', '非AI项目']
    },
    colors: {
      type: Array,
      default: () => ['#6366F1', '#E5E7EB']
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
          x: {
            stacked: true,
          },
          y: {
            stacked: true,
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
      
      // Create dataset for each value key
      const datasets = this.valueKeys.map((key, index) => {
        return {
          label: this.valueLabels[index],
          data: this.data.map(item => item[key] || 0),
          backgroundColor: this.colors[index],
          borderWidth: 1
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
  }
}
</script> 