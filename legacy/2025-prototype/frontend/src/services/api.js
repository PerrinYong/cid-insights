import axios from 'axios';

// 基础路径，在生产环境中可以修改为实际API地址
const baseURL = import.meta.env.PROD ? '/api' : '/data';

const api = axios.create({
  baseURL,
  timeout: 10000
});

export default {
  // 首页数据
  async getHomeData() {
    try {
      const { data: monthlyTrends } = await api.get('/latest/stats/trend_analysis_stats.json');
      return {
        monthlyData: monthlyTrends.monthly_trends.data,
        aiMonthlyData: monthlyTrends.ai_monthly_trends.data
      };
    } catch (error) {
      console.error('获取首页数据失败:', error);
      return {
        monthlyData: [],
        aiMonthlyData: []
      };
    }
  },

  // 标签分布数据
  async getTagsData() {
    try {
      const { data } = await api.get('/latest/stats/tag_analysis_stats.json');
      return {
        domainData: data.domain.items,
        userData: data.user.items,
        scenarioData: data.scenario.items,
        techStackData: data.tech_stack.items
      };
    } catch (error) {
      console.error('获取标签数据失败:', error);
      return {
        domainData: [],
        userData: [],
        scenarioData: [],
        techStackData: []
      };
    }
  },

  // 趋势分析数据
  async getTrendsData(period = 'month') {
    try {
      const { data } = await api.get(`/latest/stats/trend_analysis_stats.json`);
      return {
        monthlyData: data.monthly_trends.data,
        domainMonthlyData: data.domain_monthly_trends.data,
        techStackMonthlyData: data.tech_stack_monthly_trends.data,
        userMonthlyData: data.user_monthly_trends.data,
        aiMonthlyData: data.ai_monthly_trends.data
      };
    } catch (error) {
      console.error('获取趋势数据失败:', error);
      return {
        monthlyData: [],
        domainMonthlyData: [],
        techStackMonthlyData: [],
        userMonthlyData: [],
        aiMonthlyData: []
      };
    }
  },

  // 项目列表数据
  async getProjectsData() {
    try {
      const { data } = await api.get('/latest/analysis/analyzed_独立开发（一般人员）.csv');
      return data;
    } catch (error) {
      console.error('获取项目列表失败:', error);
      return [];
    }
  }
}; 