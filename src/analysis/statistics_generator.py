#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
统计数据生成器
负责生成数据分析所需的统计信息并保存到文件
包含标签分析和趋势分析的所有统计功能
"""

import os
import json
import logging
import pandas as pd
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class StatisticsGenerator:
    """统计数据生成器，负责生成数据分析所需的统计信息并保存到文件"""
    
    def __init__(self, data_dir=None):
        """
        初始化统计数据生成器
        
        Args:
            data_dir: 数据目录，默认为None（使用最新数据）
        """
        from src.config.settings import BatchManager
        
        # 设置数据目录
        self.data_dir = data_dir or BatchManager.get_batch_dir()
        self.stats_dir = os.path.join(self.data_dir, "stats")
        
        logger.info(f"初始化统计数据生成器: data_dir={self.data_dir}")
        logger.info(f"统计数据目录: {self.stats_dir}")
        
        # 创建目录
        os.makedirs(self.stats_dir, exist_ok=True)
        
        # 统计数据文件路径
        self.tag_stats_data_file = os.path.join(self.stats_dir, "tag_analysis_stats.json")
        self.trend_stats_data_file = os.path.join(self.stats_dir, "trend_analysis_stats.json")
        self.tag_report_template = os.path.join(self.stats_dir, "tag_analysis_report_template.json")
        self.trend_report_template = os.path.join(self.stats_dir, "trend_analysis_report_template.json")
        
        # 分析数据文件路径
        self.analysis_dir = os.path.join(self.data_dir, "analysis")
        self.dev_file = os.path.join(self.analysis_dir, "analyzed_独立开发（程序员）.csv")
        self.normal_file = os.path.join(self.analysis_dir, "analyzed_独立开发（一般人员）.csv")
        
        # 加载数据
        self.df = None
        self._load_data()
            
    def _load_data(self):
        """加载分析数据"""
        try:
            dfs = []
            required_columns = ['添加日期', 'domain', 'scenario', 'type', 'tech_stack', 'user']
            
            # 加载程序员数据
            if os.path.exists(self.dev_file):
                dev_df = pd.read_csv(self.dev_file)
                missing_cols = [col for col in required_columns if col not in dev_df.columns]
                if missing_cols:
                    logger.error(f"程序员数据文件缺少必要列: {missing_cols}")
                    return
                dev_df['developer_type'] = '程序员'
                dfs.append(dev_df)
                
            # 加载一般人员数据    
            if os.path.exists(self.normal_file):
                normal_df = pd.read_csv(self.normal_file)
                missing_cols = [col for col in required_columns if col not in normal_df.columns]
                if missing_cols:
                    logger.error(f"一般人员数据文件缺少必要列: {missing_cols}")
                    return
                normal_df['developer_type'] = '一般人员'
                dfs.append(normal_df)
                
            if not dfs:
                logger.error("未找到任何分析数据文件")
                return
                
            # 合并数据
            self.df = pd.concat(dfs, ignore_index=True)
            
            # 处理日期列
            if '添加日期' in self.df.columns:
                try:
                    self.df['添加日期'] = pd.to_datetime(self.df['添加日期'])
                    invalid_dates = self.df['添加日期'].isna()
                    if invalid_dates.any():
                        logger.warning(f"发现{invalid_dates.sum()}条无效日期记录，将被忽略")
                        self.df = self.df[~invalid_dates]
                    
                    self.df['year'] = self.df['添加日期'].dt.year
                    self.df['month'] = self.df['添加日期'].dt.strftime('%Y-%m')
                    self.df['quarter'] = self.df['添加日期'].dt.to_period('Q').astype(str)
                    
                    logger.info(f"日期处理完成: 年份范围 {self.df['year'].min()} - {self.df['year'].max()}")
                except Exception as e:
                    logger.error(f"日期处理失败: {e}")
                    return
            else:
                logger.error("数据中缺少添加日期列")
                return
                
            # 处理标签列
            for column in ['domain', 'scenario', 'type', 'tech_stack', 'user']:
                if column not in self.df.columns:
                    logger.error(f"数据中缺少{column}列")
                    return
                # 将空值替换为空字符串
                self.df[column] = self.df[column].fillna('')
                
            logger.info(f"成功加载数据: {len(self.df)}条记录")
            logger.info(f"数据列: {', '.join(self.df.columns)}")
            
        except Exception as e:
            logger.exception(f"加载数据失败: {e}")
            self.df = None
            
    def _save_to_file(self, data, file_path, data_type="数据"):
        """保存数据到文件"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                if isinstance(data, str):
                    f.write(data)
                else:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(f"{data_type}已保存至: {file_path}")
            return True
        except Exception as e:
            logger.exception(f"保存{data_type}失败: {e}")
            return False
            
    def _get_tag_counts(self, tag_column, top_n=None):
        """获取标签计数"""
        if self.df is None or tag_column not in self.df.columns:
            logger.error(f"标签统计失败：缺少{tag_column}列")
            return {}
            
        # 展开标签列表并计数
        all_tags = []
        for tags in self.df[tag_column].dropna():
            if isinstance(tags, str):
                # 处理多种分隔符
                tags = tags.replace('|', ',').replace('、', ',')
                tag_list = [tag.strip() for tag in tags.split(',') if tag.strip()]
                all_tags.extend(tag_list)
                
        if not all_tags:
            logger.warning(f"{tag_column}列没有有效的标签数据")
            return {}
            
        # 计数并排序
        tag_counts = Counter(all_tags)
        sorted_tags = dict(sorted(tag_counts.items(), key=lambda x: x[1], reverse=True))
        
        # 如果指定了top_n，则只返回前n个
        if top_n:
            return dict(list(sorted_tags.items())[:top_n])
        return sorted_tags
        
    def generate_tag_analysis_statistics(self, force_recompute=True):
        """生成标签分析的统计数据"""
        try:
            # 检查是否已存在统计数据且不需要强制重新计算
            if os.path.exists(self.tag_stats_data_file) and not force_recompute:
                logger.info(f"标签分析统计数据已存在: {self.tag_stats_data_file}")
                return self.tag_stats_data_file
                
            if self.df is None:
                logger.error("未能加载分析数据")
                return None
                
            # 生成各类标签的统计数据
            domain_stats = self._get_tag_counts('domain', top_n=15)
            user_stats = self._get_tag_counts('user', top_n=10)
            scenario_stats = self._get_tag_counts('scenario', top_n=10)
            type_stats = self._get_tag_counts('type', top_n=10)
            tech_stack_stats = self._get_tag_counts('tech_stack', top_n=15)
            
            # 生成功能-场景关联分析
            type_scenario_correlation = self._analyze_type_scenario_correlation()
            
            # 生成用户-场景关联分析
            user_scenario_correlation = self._analyze_user_scenario_correlation()
            
            # 将统计数据整合到模板中
            template_data = {
                "domain": {
                    "title": "项目领域分布",
                    "total": sum(domain_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(domain_stats.values()) * 100, 2)} 
                             for k, v in domain_stats.items()]
                },
                "user": {
                    "title": "目标用户分布",
                    "total": sum(user_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(user_stats.values()) * 100, 2)} 
                             for k, v in user_stats.items()]
                },
                "scenario": {
                    "title": "使用场景分布",
                    "total": sum(scenario_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(scenario_stats.values()) * 100, 2)} 
                             for k, v in scenario_stats.items()]
                },
                "type": {
                    "title": "功能类型分布",
                    "total": sum(type_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(type_stats.values()) * 100, 2)} 
                             for k, v in type_stats.items()]
                },
                "tech_stack": {
                    "title": "技术栈分布",
                    "total": sum(tech_stack_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(tech_stack_stats.values()) * 100, 2)} 
                             for k, v in tech_stack_stats.items()]
                },
                "user_scenario_correlation": user_scenario_correlation,
                "type_scenario_correlation": type_scenario_correlation
            }
            
            # 保存统计数据
            if not self._save_to_file(template_data, self.tag_stats_data_file, "标签分析统计数据"):
                return None
                
            # 同时保存报告模板
            self._save_to_file(template_data, self.tag_report_template, "标签分析报告模板")
            
            return self.tag_stats_data_file
            
        except Exception as e:
            logger.exception(f"生成标签分析统计数据失败: {e}")
            return None
            
    def _analyze_monthly_trends(self, start_year=None):
        """分析月度趋势"""
        logger.info("开始分析月度趋势")
        try:
            if self.df is None or 'month' not in self.df.columns:
                logger.error("月度趋势分析：数据不可用或缺少month列")
                return None
            
            # 按月统计项目数量
            monthly_counts = self.df['month'].value_counts().sort_index()
            
            # 如果指定了起始年份，只保留该年份之后的数据
            if start_year:
                monthly_counts = monthly_counts[monthly_counts.index >= str(start_year)]
            
            if monthly_counts.empty:
                logger.warning(f"月度趋势分析：未找到{start_year}年之后的数据")
                return None
            
            # 转换为所需的数据格式
            data = [{"month": month, "count": int(count)} for month, count in monthly_counts.items()]
            
            if not data:
                logger.warning("月度趋势分析：转换后的数据为空")
                return None
            
            logger.info(f"月度趋势分析：成功生成{len(data)}个月份的数据")
            return {"data": data}
            
        except Exception as e:
            logger.exception(f"月度趋势分析失败: {e}")
            return None
  

    def _analyze_domain_monthly_trends(self, top_domains=5):
        """分析领域月度趋势"""
        try:
            if self.df is None or 'domain' not in self.df.columns or 'month' not in self.df.columns:
                logger.error("领域月度趋势分析：数据不可用或缺少必要列")
                return None
            
            # 展开domain标签并与月份配对
            domain_month_data = []
            for _, row in self.df.iterrows():
                month = row['month']
                if pd.isna(row['domain']) or pd.isna(month):
                    continue
                domains = [d.strip() for d in str(row['domain']).split(',')]
                for domain in domains:
                    if domain:  # 确保domain不为空
                        domain_month_data.append({"domain": domain, "month": month})
            
            if not domain_month_data:
                logger.warning("领域月度趋势分析：未找到有效的领域数据")
                return None
            
            # 转换为DataFrame进行统计
            domain_df = pd.DataFrame(domain_month_data)
            
            # 获取top domains（考虑所有月份的总和）
            domain_totals = domain_df.groupby('domain').size()
            top_domains_list = domain_totals.nlargest(top_domains).index
            
            # 获取所有月份并排序
            all_months = sorted(domain_df['month'].unique())
            
            # 为每个月份统计top领域的数量
            monthly_data = []
            for month in all_months:
                month_data = {"month": month}
                for domain in top_domains_list:
                    count = len(domain_df[(domain_df['domain'] == domain) & (domain_df['month'] == month)])
                    month_data[domain] = int(count)
                monthly_data.append(month_data)
            
            if not monthly_data:
                logger.warning("领域月度趋势分析：转换后的数据为空")
                return None
            
            logger.info(f"领域月度趋势分析：成功生成{len(monthly_data)}个月份的数据")
            return {"data": monthly_data}
            
        except Exception as e:
            logger.exception(f"领域月度趋势分析失败: {e}")
            return None

    def _analyze_tech_stack_monthly_trends(self, top_techs=8):
        """分析技术栈月度趋势（拆分技术栈标签）"""
        try:
            if self.df is None or 'tech_stack' not in self.df.columns or 'month' not in self.df.columns:
                logger.error("技术栈月度趋势分析：数据不可用或缺少必要列")
                return None
            
            # 展开tech_stack标签并与月份配对
            tech_month_data = []
            for _, row in self.df.iterrows():
                month = row['month']
                if pd.isna(row['tech_stack']) or pd.isna(month):
                    continue
                
                # 处理多种分隔符并拆分标签
                tech_str = str(row['tech_stack']).replace('|', ',').replace('、', ',')
                techs = [t.strip() for t in tech_str.split(',')]
                
                for tech in techs:
                    if tech:  # 确保tech不为空
                        tech_month_data.append({"tech": tech, "month": month})
            
            if not tech_month_data:
                logger.warning("技术栈月度趋势分析：未找到有效的技术栈数据")
                return None
            
            # 转换为DataFrame进行统计
            tech_df = pd.DataFrame(tech_month_data)
            
            # 获取top techs（考虑所有月份的总和）
            tech_totals = tech_df.groupby('tech').size()
            top_techs_list = tech_totals.nlargest(top_techs).index
            
            # 获取所有月份并排序
            all_months = sorted(tech_df['month'].unique())
            
            # 为每个月份统计top技术栈的数量
            monthly_data = []
            for month in all_months:
                month_data = {"month": month}
                for tech in top_techs_list:
                    count = len(tech_df[(tech_df['tech'] == tech) & (tech_df['month'] == month)])
                    month_data[tech] = int(count)
                monthly_data.append(month_data)
            
            if not monthly_data:
                logger.warning("技术栈月度趋势分析：转换后的数据为空")
                return None
            
            logger.info(f"技术栈月度趋势分析：成功生成{len(monthly_data)}个月份的数据")
            return {"data": monthly_data}
            
        except Exception as e:
            logger.exception(f"技术栈月度趋势分析失败: {e}")
            return None


    def _analyze_type_monthly_trends(self, top_types=5):
        """分析项目类型月度趋势"""
        try:
            if self.df is None or 'type' not in self.df.columns or 'month' not in self.df.columns:
                logger.error("项目类型月度趋势分析：数据不可用或缺少必要列")
                return None
            
            # 展开type标签并与月份配对
            type_month_data = []
            for _, row in self.df.iterrows():
                month = row['month']
                if pd.isna(row['type']) or pd.isna(month):
                    continue
                
                # 处理多种分隔符并拆分标签
                type_str = str(row['type']).replace('|', ',').replace('、', ',')
                types = [t.strip() for t in type_str.split(',')]
                
                for type_item in types:
                    if type_item:  # 确保type不为空
                        type_month_data.append({"type": type_item, "month": month})
            
            if not type_month_data:
                logger.warning("项目类型月度趋势分析：未找到有效的项目类型数据")
                return None
            
            # 转换为DataFrame进行统计
            type_df = pd.DataFrame(type_month_data)
            
            # 获取top types（考虑所有月份的总和）
            type_totals = type_df.groupby('type').size()
            top_types_list = type_totals.nlargest(top_types).index
            
            # 获取所有月份并排序
            all_months = sorted(type_df['month'].unique())
            
            # 为每个月份统计top项目类型的数量
            monthly_data = []
            for month in all_months:
                month_data = {"month": month}
                for type_item in top_types_list:
                    count = len(type_df[(type_df['type'] == type_item) & (type_df['month'] == month)])
                    month_data[type_item] = int(count)
                monthly_data.append(month_data)
            
            if not monthly_data:
                logger.warning("项目类型月度趋势分析：转换后的数据为空")
                return None
            
            logger.info(f"项目类型月度趋势分析：成功生成{len(monthly_data)}个月份的数据")
            return {"data": monthly_data}
            
        except Exception as e:
            logger.exception(f"项目类型月度趋势分析失败: {e}")
            return None
        
    def _analyze_scenario_monthly_trends(self, top_users=5):
        """分析使用场景月度趋势"""
        try:
            if self.df is None or 'scenario' not in self.df.columns or 'month' not in self.df.columns:
                logger.error("使用场景月度趋势分析：数据不可用或缺少必要列")
                return None
            
            # 展开scenario标签并与月份配对
            scenario_month_data = []
            for _, row in self.df.iterrows():
                month = row['month']
                if pd.isna(row['scenario']) or pd.isna(month):
                    continue
                
                # 处理多种分隔符并拆分标签
                scenario_str = str(row['scenario']).replace('|', ',').replace('、', ',')
                scenarios = [s.strip() for s in scenario_str.split(',')]
                
                for scenario_item in scenarios:
                    if scenario_item:  # 确保scenario不为空
                        scenario_month_data.append({"scenario": scenario_item, "month": month})
            
            if not scenario_month_data:
                logger.warning("使用场景月度趋势分析：未找到有效的使用场景数据")
                return None
            
            # 转换为DataFrame进行统计
            scenario_df = pd.DataFrame(scenario_month_data)
            
            # 获取top scenarios（考虑所有月份的总和）
            scenario_totals = scenario_df.groupby('scenario').size()
            top_scenarios_list = scenario_totals.nlargest(top_users).index
            
            # 获取所有月份并排序
            all_months = sorted(scenario_df['month'].unique())
            
            # 为每个月份统计top使用场景的数量
            monthly_data = []
            for month in all_months:
                month_data = {"month": month}
                for scenario_item in top_scenarios_list:
                    count = len(scenario_df[(scenario_df['scenario'] == scenario_item) & (scenario_df['month'] == month)])
                    month_data[scenario_item] = int(count)
                monthly_data.append(month_data)
            
            if not monthly_data:
                logger.warning("使用场景月度趋势分析：转换后的数据为空")
                return None
            
            logger.info(f"使用场景月度趋势分析：成功生成{len(monthly_data)}个月份的数据")
            return {"data": monthly_data}
            
        except Exception as e:

            logger.exception(f"使用场景月度趋势分析失败: {e}")
            return None

    def _analyze_user_monthly_trends(self, top_users=5):
        """分析目标用户月度趋势"""
        try:
            if self.df is None or 'user' not in self.df.columns or 'month' not in self.df.columns:
                logger.error("目标用户月度趋势分析：数据不可用或缺少必要列")
                return None
            
            # 展开user标签并与月份配对
            user_month_data = []
            for _, row in self.df.iterrows():
                month = row['month']
                if pd.isna(row['user']) or pd.isna(month):
                    continue
                
                # 处理多种分隔符并拆分标签
                user_str = str(row['user']).replace('|', ',').replace('、', ',')
                users = [u.strip() for u in user_str.split(',')]
                
                for user_item in users:
                    if user_item:  # 确保user不为空
                        user_month_data.append({"user": user_item, "month": month})
            
            if not user_month_data:
                logger.warning("目标用户月度趋势分析：未找到有效的目标用户数据")
                return None
            
            # 转换为DataFrame进行统计
            user_df = pd.DataFrame(user_month_data)
            
            # 获取top users（考虑所有月份的总和）
            user_totals = user_df.groupby('user').size()
            top_users_list = user_totals.nlargest(top_users).index
            
            # 获取所有月份并排序
            all_months = sorted(user_df['month'].unique())
            
            # 为每个月份统计top目标用户的数量
            monthly_data = []
            for month in all_months:
                month_data = {"month": month}
                for user_item in top_users_list:
                    count = len(user_df[(user_df['user'] == user_item) & (user_df['month'] == month)])
                    month_data[user_item] = int(count)
                monthly_data.append(month_data)
            
            if not monthly_data:
                logger.warning("目标用户月度趋势分析：转换后的数据为空")
                return None
            
            logger.info(f"目标用户月度趋势分析：成功生成{len(monthly_data)}个月份的数据")
            return {"data": monthly_data}
            
        except Exception as e:
            logger.exception(f"目标用户月度趋势分析失败: {e}")
            return None


    def _analyze_ai_projects_monthly_trends(self):
        """分析AI项目月度趋势"""
        try:
            if self.df is None or 'month' not in self.df.columns:
                logger.error("AI项目月度趋势分析：数据不可用或缺少必要列")
                return None
            
            # 判断是否为AI项目的函数
            def is_ai_project(row):
                if pd.isna(row['domain']) and pd.isna(row['tech_stack']):
                    return False
                
                # 检查领域和技术栈中的AI相关关键词
                ai_keywords = {
                    'ai', 'artificial intelligence', '人工智能', '机器学习', 'machine learning',
                    'deep learning', '深度学习', 'nlp', '自然语言处理', 'neural network', '神经网络',
                    'gpt', 'chatgpt', 'stable diffusion', 'gemini', '大语言模型', 'llm'
                }
                
                domain_match = any(keyword in str(row['domain']).lower() for keyword in ai_keywords)
                tech_match = any(keyword in str(row['tech_stack']).lower() for keyword in ai_keywords)
                
                return domain_match or tech_match
            
            # 标记每个项目是否为AI项目
            self.df['is_ai'] = self.df.apply(is_ai_project, axis=1)
            
            # 按月统计AI项目和非AI项目数量
            monthly_stats = []
            for month in sorted(self.df['month'].unique()):
                month_data = self.df[self.df['month'] == month]
                ai_count = month_data['is_ai'].sum()
                total_count = len(month_data)
                other_count = total_count - ai_count
                
                if total_count > 0:  # 只添加有数据的月份
                    monthly_stats.append({
                        "month": month,
                        "ai_count": int(ai_count),
                        "other_count": int(other_count),
                        "ai_percentage": round(ai_count / total_count * 100, 2)
                    })
            
            if not monthly_stats:
                logger.warning("AI项目月度趋势分析：未找到有效数据")
                return None
            
            logger.info(f"AI项目月度趋势分析：成功生成{len(monthly_stats)}个月份的数据")
            return {"data": monthly_stats}
            
        except Exception as e:
            logger.exception(f"AI项目月度趋势分析失败: {e}")
            return None

    def generate_trend_analysis_statistics(self, force_recompute=True):
        """生成趋势分析的统计数据"""
        try:
            # 检查是否已存在统计数据且不需要强制重新计算
            if os.path.exists(self.trend_stats_data_file) and not force_recompute:
                logger.info(f"趋势分析统计数据已存在: {self.trend_stats_data_file}")
                return self.trend_stats_data_file
            
            if self.df is None:
                logger.error("未能加载分析数据")
                return None
            
            # 生成各类趋势统计数据
            monthly_trends = self._analyze_monthly_trends(start_year=2020)
            
            # 使用新的月度趋势分析方法
            domain_monthly_trends = self._analyze_domain_monthly_trends(top_domains=5)
            scenario_monthly_trends = self._analyze_scenario_monthly_trends(top_users=5)
            type_monthly_trends = self._analyze_type_monthly_trends(top_types=5)
            tech_stack_monthly_trends = self._analyze_tech_stack_monthly_trends(top_techs=8)
            user_monthly_trends = self._analyze_user_monthly_trends(top_users=5)
            ai_monthly_trends = self._analyze_ai_projects_monthly_trends()

            template_data = {
                "monthly_trends": monthly_trends,
                "domain_monthly_trends": domain_monthly_trends,
                "scenario_monthly_trends": scenario_monthly_trends,
                "type_monthly_trends": type_monthly_trends,
                "tech_stack_monthly_trends": tech_stack_monthly_trends,
                "user_monthly_trends": user_monthly_trends,
                "ai_monthly_trends": ai_monthly_trends
            }
            
            # 保存统计数据
            if not self._save_to_file(template_data, self.trend_stats_data_file, "趋势分析统计数据"):
                return None
            
            # 同时保存报告模板
            self._save_to_file(template_data, self.trend_report_template, "趋势分析报告模板")
            
            return self.trend_stats_data_file
            
        except Exception as e:
            logger.exception(f"生成趋势分析统计数据失败: {e}")
            return None
            
    def generate_all_statistics(self, force_recompute=False):
        """生成所有统计数据"""
        results = {
            'tag_stats': None,
            'trend_stats': None
        }
        
        # 生成标签分析统计数据
        tag_stats = self.generate_tag_analysis_statistics(force_recompute=force_recompute)
        if tag_stats:
            results['tag_stats'] = tag_stats
            
        # 生成趋势分析统计数据
        trend_stats = self.generate_trend_analysis_statistics(force_recompute=force_recompute)
        if trend_stats:
            results['trend_stats'] = trend_stats
        
        return results

# 测试代码
if __name__ == "__main__":
    from src.config.settings import BatchManager
    
    # 获取最新批次ID
    batch_id = BatchManager.get_latest_batch_id()
    data_dir = BatchManager.get_batch_dir(batch_id)
    
    generator = StatisticsGenerator(data_dir)
    
    # 生成统计数据
    print("\n=== 生成标签分析统计数据 ===")
    tag_stats = generator.generate_tag_analysis_statistics()
    
    print("\n=== 生成趋势分析统计数据 ===")
    trend_stats = generator.generate_trend_analysis_statistics()
    
    if tag_stats and trend_stats:
        print("\n✅ 所有统计数据生成成功!")
    else:
        print("\n❌ 部分统计数据生成失败，请检查日志")

    # 重新生成所有统计数据
    stats = generator.generate_all_statistics(force_recompute=True)
    
    if all(stats.values()):
        print("\n✅ 所有统计数据重新生成成功!")
    else:
        print("\n❌ 部分统计数据重新生成失败，请检查日志") 