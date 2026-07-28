#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
可视化生成器
负责将统计数据转换为可视化图表
支持生成饼图和趋势图
"""

import os
import json
import logging
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from matplotlib.ticker import MaxNLocator
import seaborn as sns
import sys
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend

# 配置日志
logger = logging.getLogger(__name__)

class Visualizer:
    """可视化生成器，负责将统计数据转换为可视化图表"""

    def __init__(self, stats_dir, output_dir):
        """初始化可视化生成器"""
        self.stats_dir = stats_dir
        self.output_dir = output_dir
        
        # 统计数据文件路径
        self.tag_stats_file = os.path.join(stats_dir, "tag_analysis_stats.json")
        self.trend_stats_file = os.path.join(stats_dir, "trend_analysis_stats.json")
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        # 设置中文字体
        self._setup_chinese_font()
        
        # 设置Seaborn样式
        sns.set_style("whitegrid")
        
        logger.info(f"初始化可视化生成器: stats_dir={stats_dir}, output_dir={output_dir}")

    def _setup_chinese_font(self):
        """设置Matplotlib支持中文显示，使用项目内置字体"""
        try:
            import matplotlib.font_manager as fm
            import matplotlib as mpl
            from matplotlib import font_manager
            
            # 确定assets目录路径
            current_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(os.path.dirname(current_dir))
            assets_dir = os.path.join(project_root, 'assets')
            
            # 字体文件路径
            chinese_font_path = os.path.join(assets_dir, 'SourceHanSansCN-Normal.otf')
            english_font_path = os.path.join(assets_dir, 'NotoSans-Regular.ttf')
            
            # 检查字体文件是否存在
            if os.path.exists(chinese_font_path):
                logger.info(f"使用中文字体: {chinese_font_path}")
                
                # 使用更直接的方法注册字体
                font_files = font_manager.findSystemFonts(fontpaths=[assets_dir])
                for font_file in font_files:
                    font_manager.fontManager.addfont(font_file)
                
                # 创建字体属性对象
                self.chinese_font_prop = fm.FontProperties(fname=chinese_font_path)
                
                # 确保中文字体被设置为默认字体
                plt.rcParams['font.family'] = ['sans-serif']
                plt.rcParams['font.sans-serif'] = ['Source Han Sans CN Normal', 'SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
                plt.rcParams['axes.unicode_minus'] = False
                
                # 清除字体缓存
                fm._rebuild()  # Try older method if available
                
                # 如果_rebuild()不可用，尝试其他方法
                if hasattr(fm, '_get_font_cache'):
                    fm._get_font_cache().clear()
                if hasattr(fm.fontManager, '_get_font') and hasattr(fm.fontManager._get_font, 'cache_clear'):
                    fm.fontManager._get_font.cache_clear()
                    
                # 备份英文字体
                self.english_font_prop = fm.FontProperties(fname=english_font_path if os.path.exists(english_font_path) else None)
            else:
                logger.warning(f"未找到中文字体文件: {chinese_font_path}")
                self.chinese_font_prop = None
                self.english_font_prop = None
                
        except Exception as e:
            logger.warning(f"设置字体失败: {e}")
            self.chinese_font_prop = None
            self.english_font_prop = None

    def _save_figure(self, fig, filename):
        """保存图表，确保中文正确显示"""
        try:
            import matplotlib.font_manager as fm
            import matplotlib as mpl
            from matplotlib import text
            
            filepath = os.path.join(self.output_dir, filename)
            if not filepath.lower().endswith(('.png', '.jpg', '.jpeg', '.pdf', '.svg')):
                filepath = f"{filepath}.png"
                
            # 创建中文字体属性
            if self.chinese_font_prop is None:
                # 如果之前没有成功加载字体，重新尝试
                current_dir = os.path.dirname(os.path.abspath(__file__))
                project_root = os.path.dirname(os.path.dirname(current_dir))
                assets_dir = os.path.join(project_root, 'assets')
                chinese_font_path = os.path.join(assets_dir, 'SourceHanSansCN-Normal.otf')
                if os.path.exists(chinese_font_path):
                    self.chinese_font_prop = fm.FontProperties(fname=chinese_font_path)
            
            if self.chinese_font_prop:
                # 遍历图形中的所有文本对象，设置中文字体
                for ax in fig.get_axes():
                    # 设置标题字体
                    if ax.get_title():
                        ax.set_title(ax.get_title(), fontproperties=self.chinese_font_prop)
                    
                    # 设置坐标轴标签字体
                    if ax.get_xlabel():
                        ax.set_xlabel(ax.get_xlabel(), fontproperties=self.chinese_font_prop)
                    if ax.get_ylabel():
                        ax.set_ylabel(ax.get_ylabel(), fontproperties=self.chinese_font_prop)
                        
                    # 设置图例字体
                    legend = ax.get_legend()
                    if legend:
                        for text_obj in legend.get_texts():
                            text_obj.set_fontproperties(self.chinese_font_prop)
                        if legend.get_title():
                            legend.get_title().set_fontproperties(self.chinese_font_prop)
                    
                    # 遍历所有文本对象，包括自定义文本注释
                    for artist in ax.get_children():
                        if isinstance(artist, text.Text):
                            artist.set_fontproperties(self.chinese_font_prop)
            
            # 使用SVG格式保存 - 这通常可以更好地处理中文字体
            dpi = 300
            fig.savefig(
                filepath,
                format='png',
                dpi=dpi,
                bbox_inches='tight',
                pad_inches=0.2
            )
            
            plt.close(fig)
            logger.info(f"图表已保存至: {filepath}")
            return filepath
        except Exception as e:
            logger.exception(f"保存图表失败: {e}")
            plt.close(fig)
            return None
        
    def _load_stats_data(self, file_path):
        """加载统计数据"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return data
        except Exception as e:
            logger.exception(f"加载统计数据失败: {e}")
            return None
            
  
            
    def generate_pie_chart(self, data, title, filename, limit=8):
        """生成饼图"""
        try:
            if not data or 'items' not in data:
                logger.error(f"生成饼图失败: 数据格式无效")
                return None
                
            items = data['items'][:limit]  # 限制显示的项数
            labels = [item['name'] for item in items]
            sizes = [item['count'] for item in items]
            
            # 检查数据
            if not labels or not sizes:
                logger.error(f"生成饼图失败: 没有有效数据")
                return None
                
            # 创建饼图
            fig, ax = plt.subplots(figsize=(10, 8))
            
            wedges, texts, autotexts = ax.pie(
                sizes, 
                labels=None,  # 不在饼图上直接显示标签
                autopct='%1.1f%%', 
                startangle=90,
                shadow=False
            )
            
            # 调整文本样式
            plt.setp(autotexts, size=10, weight="bold")
            
            # 添加图例 - 使用中文字体
            if hasattr(self, 'chinese_font_prop') and self.chinese_font_prop:
                legend = ax.legend(
                    wedges, 
                    [f"{l} ({s})" for l, s in zip(labels, sizes)],
                    title=data.get('title', title),
                    loc="center left",
                    bbox_to_anchor=(1, 0, 0.5, 1)
                )
                
                # 设置图例标题字体
                legend.get_title().set_fontproperties(self.chinese_font_prop)
                
                # 设置图例文本字体
                for text in legend.get_texts():
                    text.set_fontproperties(self.chinese_font_prop)
            else:
                ax.legend(
                    wedges, 
                    [f"{l} ({s})" for l, s in zip(labels, sizes)],
                    title=data.get('title', title),
                    loc="center left",
                    bbox_to_anchor=(1, 0, 0.5, 1)
                )
            
            # 添加标题 - 使用中文字体
            if hasattr(self, 'chinese_font_prop') and self.chinese_font_prop:
                ax.set_title(data.get('title', title), fontproperties=self.chinese_font_prop)
            else:
                ax.set_title(data.get('title', title))
            
            # 等比例显示
            ax.axis('equal')
            
            # 保存图表
            return self._save_figure(fig, filename)
            
        except Exception as e:
            logger.exception(f"生成饼图失败: {e}")
            plt.close()
            return None
            
    def generate_trend_line_chart(self, data, title, filename, x_key, y_key, label=None):
        """生成简单趋势线图"""
        try:
            if not data or 'data' not in data:
                logger.error(f"生成趋势线图失败: 数据格式无效")
                return None
                
            items = data['data']
            x_values = [item[x_key] for item in items]
            y_values = [item[y_key] for item in items]
            
            # 检查数据
            if not x_values or not y_values:
                logger.error(f"生成趋势线图失败: 没有有效数据")
                return None
                
            # 创建趋势图
            fig, ax = plt.subplots(figsize=(12, 6))
            
            # 使用数字索引作为x轴值，避免中文字符问题
            x_indices = np.arange(len(x_values))
            ax.plot(x_indices, y_values, marker='o', linewidth=2, label=label or y_key)
            
            # 使用自定义字体设置文本元素
            if hasattr(self, 'chinese_font_prop') and self.chinese_font_prop:
                # 添加标题和标签
                ax.set_title(title, fontproperties=self.chinese_font_prop)
                ax.set_xlabel(x_key, fontproperties=self.chinese_font_prop)
                ax.set_ylabel("数量", fontproperties=self.chinese_font_prop)
                
                # 设置x轴刻度和标签
                ax.set_xticks(x_indices)
                ax.set_xticklabels(x_values, rotation=45, fontproperties=self.english_font_prop)
                
                # 设置图例字体
                if label:
                    legend = ax.legend(loc='best')
                    for text in legend.get_texts():
                        text.set_fontproperties(self.chinese_font_prop)
            else:
                # 添加标题和标签
                ax.set_title(title)
                ax.set_xlabel(x_key)
                ax.set_ylabel("数量")
                
                # 设置x轴刻度和标签
                ax.set_xticks(x_indices)
                ax.set_xticklabels(x_values, rotation=45)
                
                # 设置图例
                if label:
                    ax.legend(loc='best')
            
            # 添加网格
            ax.grid(True, linestyle='--', alpha=0.7)
            
            # 使y轴从0开始
            ax.set_ylim(bottom=0)
            
            # 将y轴设置为整数
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))
            
            # 调整布局 - 但先确保所有文本元素都有正确的字体
            fig.tight_layout()
            
            # 保存图表
            return self._save_figure(fig, filename)
            
        except Exception as e:
            logger.exception(f"生成趋势线图失败: {e}")
            plt.close()
            return None
            

            
    def generate_multi_trend_line_chart(self, data, title, filename, x_key, y_keys=None, labels=None):
        """生成多条线的趋势图"""
        try:
            if not data or 'data' not in data:
                logger.error(f"生成多线趋势图失败: 数据格式无效")
                return None
                
            items = data['data']
            if not items:
                logger.error(f"生成多线趋势图失败: 数据为空")
                return None
                
            # 如果未指定y_keys，使用数据中除x_key外的所有键
            if not y_keys:
                # 获取第一个数据项中除x_key外的所有键
                y_keys = [k for k in items[0].keys() if k != x_key]
                
            # 如果未指定标签，使用y_keys作为标签
            if not labels:
                labels = y_keys
                
            # 如果标签和y_keys数量不匹配，记录警告
            if labels and len(labels) != len(y_keys):
                logger.warning(f"标签数量与数据系列数量不匹配: {len(labels)} vs {len(y_keys)}")
                # 使用y_keys作为标签
                labels = y_keys
                
            # 创建趋势图
            fig, ax = plt.subplots(figsize=(12, 6))
            
            # 提取x轴数据，使用索引值来避免matplotlib.category警告
            x_values = [item[x_key] for item in items]
            x_indices = np.arange(len(x_values))
            
            # 为每个y_key绘制一条线
            for i, y_key in enumerate(y_keys):
                y_values = []
                for item in items:
                    # 如果该项有这个键，加入值；否则加入0
                    y_values.append(item.get(y_key, 0))
                    
                label = labels[i] if i < len(labels) else y_key
                ax.plot(x_indices, y_values, marker='o', linewidth=2, label=label)
                
            # 使用自定义字体
            if hasattr(self, 'chinese_font_prop') and self.chinese_font_prop:
                # 添加标题和标签
                ax.set_title(title, fontproperties=self.chinese_font_prop)
                ax.set_xlabel(x_key, fontproperties=self.chinese_font_prop)
                ax.set_ylabel("数量", fontproperties=self.chinese_font_prop)
                
                # 设置x轴刻度和标签
                ax.set_xticks(x_indices)
                ax.set_xticklabels(x_values, rotation=45, fontproperties=self.english_font_prop)
                
                # 设置图例字体
                legend = ax.legend(loc='best')
                for text in legend.get_texts():
                    text.set_fontproperties(self.chinese_font_prop)
            else:
                # 添加标题和标签
                ax.set_title(title)
                ax.set_xlabel(x_key)
                ax.set_ylabel("数量")
                
                # 设置x轴刻度和标签
                ax.set_xticks(x_indices)
                ax.set_xticklabels(x_values, rotation=45)
                
                # 设置图例
                ax.legend(loc='best')
            
            # 添加网格
            ax.grid(True, linestyle='--', alpha=0.7)
            
            # 使y轴从0开始
            ax.set_ylim(bottom=0)
            
            # 将y轴设置为整数
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))
            
            # 调整布局
            plt.tight_layout()
            
            # 保存图表
            return self._save_figure(fig, filename)
            
        except Exception as e:
            logger.exception(f"生成多线趋势图失败: {e}")
            plt.close()
                

            
    def generate_stacked_bar_chart(self, data, title, filename, x_key, y_keys=None, labels=None):
        """生成堆叠柱状图"""
        try:
            if not data or 'data' not in data:
                logger.error(f"生成堆叠柱状图失败: 数据格式无效")
                return None
                
            items = data['data']
            if not items:
                logger.error(f"生成堆叠柱状图失败: 数据为空")
                return None
                
            # 如果未指定y_keys，使用数据中除x_key外的所有键
            if not y_keys:
                # 获取第一个数据项中除x_key外的所有键
                y_keys = [k for k in items[0].keys() if k != x_key]
                
            # 如果未指定标签，使用y_keys作为标签
            if not labels:
                labels = y_keys
                
            # 创建柱状图
            fig, ax = plt.subplots(figsize=(12, 6))
            
            # 提取x轴数据，使用索引值来避免matplotlib.category警告
            x_values = [item[x_key] for item in items]
            x_pos = np.arange(len(x_values))
            
            # 为每个y_key创建一组柱子
            bottom = np.zeros(len(x_values))
            for i, y_key in enumerate(y_keys):
                y_values = [item.get(y_key, 0) for item in items]
                label = labels[i] if i < len(labels) else y_key
                ax.bar(x_pos, y_values, bottom=bottom, label=label)
                bottom += y_values
            
            # 使用自定义字体
            if hasattr(self, 'chinese_font_prop') and self.chinese_font_prop:
                # 添加标题和标签
                ax.set_title(title, fontproperties=self.chinese_font_prop)
                ax.set_xlabel(x_key, fontproperties=self.chinese_font_prop)
                ax.set_ylabel("数量", fontproperties=self.chinese_font_prop)
                
                # 设置x轴刻度和标签
                ax.set_xticks(x_pos)
                ax.set_xticklabels(x_values, rotation=45, fontproperties=self.english_font_prop)
                
                # 设置图例字体
                legend = ax.legend(loc='upper right')
                for text in legend.get_texts():
                    text.set_fontproperties(self.chinese_font_prop)
            else:
                # 添加标题和标签
                ax.set_title(title)
                ax.set_xlabel(x_key)
                ax.set_ylabel("数量")
                
                # 设置x轴刻度和标签
                ax.set_xticks(x_pos)
                ax.set_xticklabels(x_values, rotation=45)
                
                # 设置图例
                ax.legend(loc='upper right')
            
            # 添加网格
            ax.grid(True, linestyle='--', alpha=0.7, axis='y')
            
            # 使y轴从0开始
            ax.set_ylim(bottom=0)
            
            # 将y轴设置为整数
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))
            
            # 调整布局
            plt.tight_layout()
            
            # 保存图表
            return self._save_figure(fig, filename)
            
        except Exception as e:
            logger.exception(f"生成堆叠柱状图失败: {e}")
            plt.close()
            return None
            
    def generate_tag_visualizations(self):
        """生成标签分析可视化"""
        results = {}
        
        # 加载标签分析统计数据
        tag_stats = self._load_stats_data(self.tag_stats_file)
        if not tag_stats:
            logger.error("标签分析统计数据加载失败")
            return results
            
        # 生成饼图：项目领域分布
        if 'domain' in tag_stats:
            results['domain_pie'] = self.generate_pie_chart(
                tag_stats['domain'], 
                "项目领域分布", 
                "domain_distribution_pie.png"
            )
            
        # 生成饼图：目标用户分布
        if 'user' in tag_stats:
            results['user_pie'] = self.generate_pie_chart(
                tag_stats['user'], 
                "目标用户分布", 
                "user_distribution_pie.png"
            )
            
        # 生成饼图：使用场景分布
        if 'scenario' in tag_stats:
            results['scenario_pie'] = self.generate_pie_chart(
                tag_stats['scenario'], 
                "使用场景分布", 
                "scenario_distribution_pie.png"
            )
            
        # 生成饼图：功能类型分布
        if 'type' in tag_stats:
            results['type_pie'] = self.generate_pie_chart(
                tag_stats['type'], 
                "功能类型分布", 
                "type_distribution_pie.png"
            )
            
        # 生成饼图：技术栈分布
        if 'tech_stack' in tag_stats:
            results['tech_stack_pie'] = self.generate_pie_chart(
                tag_stats['tech_stack'], 
                "技术栈分布", 
                "tech_stack_distribution_pie.png",
                limit=10
            )
            
        return results
        
    def generate_trend_visualizations(self):
        """生成趋势分析可视化"""
        results = {}
        
        # 加载趋势分析统计数据
        trend_stats = self._load_stats_data(self.trend_stats_file)
        if not trend_stats:
            logger.error("趋势分析统计数据加载失败")
            return results
            
        # 生成趋势图：月度项目数量
        if 'monthly_trends' in trend_stats:
            results['monthly_trends'] = self.generate_trend_line_chart(
                trend_stats['monthly_trends'],
                "月度项目数量趋势",
                "monthly_projects_trend.png",
                "month",
                "count",
                "项目数量"
            )
            
        # 生成趋势图：领域月度趋势
        if 'domain_monthly_trends' in trend_stats:
            results['domain_monthly_trends'] = self.generate_multi_trend_line_chart(
                trend_stats['domain_monthly_trends'],
                "主要领域月度趋势",
                "domain_monthly_trends.png",
                "month"
            )
            
        # 生成趋势图：技术栈月度趋势
        if 'tech_stack_monthly_trends' in trend_stats:
            results['tech_stack_monthly_trends'] = self.generate_multi_trend_line_chart(
                trend_stats['tech_stack_monthly_trends'],
                "主要技术栈月度趋势",
                "tech_stack_monthly_trends.png",
                "month"
            )
            
        # 生成趋势图：项目类型月度趋势
        if 'type_monthly_trends' in trend_stats:
            results['type_monthly_trends'] = self.generate_multi_trend_line_chart(
                trend_stats['type_monthly_trends'],
                "项目类型月度趋势",
                "type_monthly_trends.png",
                "month"
            )
            
        # 生成趋势图：使用场景月度趋势
        if 'scenario_monthly_trends' in trend_stats:
            results['scenario_monthly_trends'] = self.generate_multi_trend_line_chart(
                trend_stats['scenario_monthly_trends'],
                "使用场景月度趋势",
                "scenario_monthly_trends.png",
                "month"
            )
            
        # 生成趋势图：目标用户月度趋势
        if 'user_monthly_trends' in trend_stats:
            results['user_monthly_trends'] = self.generate_multi_trend_line_chart(
                trend_stats['user_monthly_trends'],
                "目标用户月度趋势",
                "user_monthly_trends.png",
                "month"
            )
            
        # 生成趋势图：AI项目比例
        if 'ai_monthly_trends' in trend_stats:
            # 创建多线趋势图
            results['ai_monthly_trends'] = self.generate_multi_trend_line_chart(
                trend_stats['ai_monthly_trends'],
                "AI项目月度趋势",
                "ai_monthly_trends.png",
                "month",
                ["ai_count", "other_count"],
                ["AI相关项目", "其他项目"]
            )
            
            # 创建堆叠柱状图
            results['ai_monthly_stacked'] = self.generate_stacked_bar_chart(
                trend_stats['ai_monthly_trends'],
                "AI项目占比趋势",
                "ai_monthly_stacked.png",
                "month",
                ["ai_count", "other_count"],
                ["AI相关项目", "其他项目"]
            )
            
        return results
        
    def generate_all_visualizations(self):
        """生成所有可视化"""
        results = {}
        
        # 生成标签分析可视化
        tag_results = self.generate_tag_visualizations()
        results.update(tag_results)
        
        # 生成趋势分析可视化
        trend_results = self.generate_trend_visualizations()
        results.update(trend_results)
        
        return results
