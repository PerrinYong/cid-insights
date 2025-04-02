#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
步骤5: 可视化统计数据
使用步骤4生成的统计数据文件进行可视化展示
"""

import os
import logging
import json
import matplotlib.pyplot as plt
import matplotlib
from pathlib import Path
import pandas as pd
from src.config.settings import BatchManager, DATA_DIR

# 设置中文字体支持
matplotlib.rcParams['font.sans-serif'] = ['SimHei']  # 用于显示中文标签
matplotlib.rcParams['axes.unicode_minus'] = False  # 用于正常显示负号

# 配置日志
logger = logging.getLogger(__name__)

def visualize_data(batch_id=None):
    """
    根据统计数据步骤(step4)生成的统计数据进行可视化
    
    Args:
        batch_id: 批次ID，默认为None（使用最新批次）
    
    Returns:
        bool: 成功返回True，失败返回False
    """
    try:
        # 获取批次目录
        batch_dir = BatchManager.get_batch_dir(batch_id)
        batch_id = os.path.basename(str(batch_dir))
        logger.info(f"批次目录: {batch_dir}")
        
        # 确保使用完整路径
        if not str(batch_dir).startswith(str(DATA_DIR)):
            # 如果batch_dir不是完整路径，则构建完整路径
            full_batch_dir = os.path.join(DATA_DIR, str(batch_dir))
            logger.info(f"转换相对路径为完整路径: {batch_dir} -> {full_batch_dir}")
            batch_dir = full_batch_dir
        
        logger.info(f"完整批次目录: {batch_dir}")
        
        # 统计数据目录和可视化输出目录
        stats_dir = os.path.join(batch_dir, "stats")
        visualization_dir = os.path.join(batch_dir, "visualization")
        
        # 确保目录存在
        os.makedirs(visualization_dir, exist_ok=True)
        
        # 检查统计数据目录是否存在
        if not os.path.exists(stats_dir):
            logger.error(f"统计数据目录不存在: {stats_dir}，请先运行步骤4生成统计数据")
            print(f"\n❌ 错误: 统计数据目录不存在: {stats_dir}，请先运行步骤4生成统计数据\n")
            return False
        
        # 检查必要的统计数据文件是否存在
        tag_stats_file = os.path.join(stats_dir, "tag_analysis_stats.json")
        trend_stats_file = os.path.join(stats_dir, "trend_analysis_stats.json")
        
        if not os.path.exists(tag_stats_file):
            logger.warning(f"标签统计数据文件不存在: {tag_stats_file}，将跳过标签可视化")
        
        if not os.path.exists(trend_stats_file):
            logger.warning(f"趋势统计数据文件不存在: {trend_stats_file}，将跳过趋势可视化")
        
        if not os.path.exists(tag_stats_file) and not os.path.exists(trend_stats_file):
            logger.error("没有找到任何统计数据文件，无法进行可视化")
            print("\n❌ 错误: 没有找到任何统计数据文件，无法进行可视化\n")
            return False
            
        # 运行标签可视化
        tag_success = False
        if os.path.exists(tag_stats_file):
            logger.info("根据统计数据生成标签分析可视化...")
            tag_success = visualize_tags(stats_dir, visualization_dir)
            if tag_success:
                logger.info("标签可视化成功!")
            else:
                logger.error("标签可视化失败")
        
        # 运行趋势可视化
        trend_success = False
        if os.path.exists(trend_stats_file):
            logger.info("根据统计数据生成趋势分析可视化...")
            trend_success = visualize_trends(stats_dir, visualization_dir)
            if trend_success:
                logger.info("趋势可视化成功!")
            else:
                logger.error("趋势可视化失败")
        
        # 更新批次状态
        if tag_success or trend_success:
            BatchManager.update_batch_status(batch_id, "visualized", "visualize")
            logger.info(f"可视化分析完成! 结果保存在: {visualization_dir}")
            print(f"\n✅ 可视化分析完成! 结果保存在: {visualization_dir}\n")
            return True
        else:
            logger.error("所有可视化分析都失败")
            print("\n❌ 错误: 所有可视化分析都失败\n")
            return False
        
    except Exception as e:
        logger.exception(f"可视化分析过程中发生错误: {e}")
        print(f"\n❌ 可视化分析错误: {str(e)}\n")
        if batch_id:
            BatchManager.update_batch_status(batch_id, "failed_visualization", None)
        return False

def visualize_tags(stats_dir, output_dir):
    """可视化标签分析数据"""
    try:
        # 主标签统计数据文件
        tag_stats_file = os.path.join(stats_dir, "tag_analysis_stats.json")
        
        # 检查文件是否存在
        if not os.path.exists(tag_stats_file):
            logger.error(f"标签统计数据文件不存在: {tag_stats_file}")
            return False
        
        # 读取tag_analysis_stats.json
        with open(tag_stats_file, 'r', encoding='utf-8') as f:
            tag_stats = json.load(f)
        
        # 检查详细统计文件（可能由statistics_generator分别生成的）
        detail_files = {
            "domain": os.path.join(stats_dir, "domain_stats.json"),
            "user": os.path.join(stats_dir, "user_stats.json"),
            "scenario": os.path.join(stats_dir, "scenario_stats.json"),
            "type": os.path.join(stats_dir, "type_stats.json"),
            "tech_stack": os.path.join(stats_dir, "tech_stack_stats.json")
        }
        
        # 检查并使用的可视化函数
        success = False
        
        # 领域分布可视化
        if os.path.exists(detail_files["domain"]):
            logger.info("使用专用域文件进行领域分布可视化...")
            success |= _create_pie_chart(
                detail_files["domain"], 
                os.path.join(output_dir, "domain_distribution.png"), 
                "项目领域分布"
            )
        elif "domain" in tag_stats:
            logger.info("使用主标签文件进行领域分布可视化...")
            success |= _create_pie_chart_from_json(
                tag_stats["domain"],
                os.path.join(output_dir, "domain_distribution.png"), 
                "项目领域分布"
            )
        
        # 用户分布可视化
        if os.path.exists(detail_files["user"]):
            logger.info("使用专用文件进行用户分布可视化...")
            success |= _create_pie_chart(
                detail_files["user"], 
                os.path.join(output_dir, "user_distribution.png"), 
                "目标用户分布"
            )
        elif "user" in tag_stats:
            logger.info("使用主标签文件进行用户分布可视化...")
            success |= _create_pie_chart_from_json(
                tag_stats["user"],
                os.path.join(output_dir, "user_distribution.png"), 
                "目标用户分布"
            )
            
        # 使用场景分布可视化
        if os.path.exists(detail_files["scenario"]):
            logger.info("使用专用文件进行场景分布可视化...")
            success |= _create_pie_chart(
                detail_files["scenario"], 
                os.path.join(output_dir, "scenario_distribution.png"), 
                "使用场景分布"
            )
        elif "scenario" in tag_stats:
            logger.info("使用主标签文件进行场景分布可视化...")
            success |= _create_pie_chart_from_json(
                tag_stats["scenario"],
                os.path.join(output_dir, "scenario_distribution.png"), 
                "使用场景分布"
            )
            
        # 功能类型分布可视化
        if os.path.exists(detail_files["type"]):
            logger.info("使用专用文件进行功能类型可视化...")
            success |= _create_pie_chart(
                detail_files["type"], 
                os.path.join(output_dir, "type_distribution.png"), 
                "功能类型分布"
            )
        elif "type" in tag_stats:
            logger.info("使用主标签文件进行功能类型可视化...")
            success |= _create_pie_chart_from_json(
                tag_stats["type"],
                os.path.join(output_dir, "type_distribution.png"), 
                "功能类型分布"
            )
            
        # 技术栈分布可视化
        if os.path.exists(detail_files["tech_stack"]):
            logger.info("使用专用文件进行技术栈可视化...")
            success |= _create_horizontal_bar(
                detail_files["tech_stack"],
                os.path.join(output_dir, "tech_stack_distribution.png"),
                "技术栈分布"
            )
        elif "tech_stack" in tag_stats:
            logger.info("使用主标签文件进行技术栈可视化...")
            success |= _create_horizontal_bar_from_json(
                tag_stats["tech_stack"],
                os.path.join(output_dir, "tech_stack_distribution.png"),
                "技术栈分布"
            )
            
        return success
    except Exception as e:
        logger.exception(f"标签可视化过程中发生错误: {e}")
        return False

def visualize_trends(stats_dir, output_dir):
    """可视化趋势分析数据"""
    try:
        # 主趋势统计数据文件
        trend_stats_file = os.path.join(stats_dir, "trend_analysis_stats.json")
        
        # 检查文件是否存在
        if not os.path.exists(trend_stats_file):
            logger.error(f"趋势统计数据文件不存在: {trend_stats_file}")
            return False
        
        # 读取trend_analysis_stats.json
        with open(trend_stats_file, 'r', encoding='utf-8') as f:
            trend_stats = json.load(f)
        
        # 检查详细趋势文件
        detail_files = {
            "monthly": os.path.join(stats_dir, "monthly_trends.json"),
            "domain": os.path.join(stats_dir, "domain_yearly_trends.json"),
            "ai": os.path.join(stats_dir, "ai_projects_trends.json"),
            "tech": os.path.join(stats_dir, "tech_stack_trends.json")
        }
        
        success = False
        
        # 月度趋势可视化
        if os.path.exists(detail_files["monthly"]):
            logger.info("使用专用文件进行月度趋势可视化...")
            success |= _create_line_chart(
                detail_files["monthly"],
                os.path.join(output_dir, "monthly_trends.png"),
                "月度项目趋势"
            )
        elif "monthly_trends" in trend_stats:
            logger.info("使用主趋势文件进行月度趋势可视化...")
            success |= _create_line_chart_from_json(
                trend_stats["monthly_trends"],
                os.path.join(output_dir, "monthly_trends.png"),
                "月度项目趋势"
            )
            
        # 领域年度趋势可视化
        if os.path.exists(detail_files["domain"]):
            logger.info("使用专用文件进行领域年度趋势可视化...")
            success |= _create_stacked_area(
                detail_files["domain"],
                os.path.join(output_dir, "domain_yearly_trends.png"),
                "领域年度趋势"
            )
        elif "domain_yearly_trends" in trend_stats:
            logger.info("使用主趋势文件进行领域年度趋势可视化...")
            success |= _create_stacked_area_from_json(
                trend_stats["domain_yearly_trends"],
                os.path.join(output_dir, "domain_yearly_trends.png"),
                "领域年度趋势"
            )
            
        # AI项目趋势可视化
        if os.path.exists(detail_files["ai"]):
            logger.info("使用专用文件进行AI项目趋势可视化...")
            success |= _create_comparison_chart(
                detail_files["ai"],
                os.path.join(output_dir, "ai_projects_trends.png"),
                "AI项目趋势"
            )
        elif "ai_projects_trends" in trend_stats:
            logger.info("使用主趋势文件进行AI项目趋势可视化...")
            success |= _create_comparison_chart_from_json(
                trend_stats["ai_projects_trends"],
                os.path.join(output_dir, "ai_projects_trends.png"),
                "AI项目趋势"
            )
            
        # 技术栈趋势可视化
        if os.path.exists(detail_files["tech"]):
            logger.info("使用专用文件进行技术栈趋势可视化...")
            success |= _create_heatmap(
                detail_files["tech"],
                os.path.join(output_dir, "tech_stack_trends.png"),
                "技术栈趋势"
            )
        elif "tech_stack_trends" in trend_stats:
            logger.info("使用主趋势文件进行技术栈趋势可视化...")
            success |= _create_heatmap_from_json(
                trend_stats["tech_stack_trends"],
                os.path.join(output_dir, "tech_stack_trends.png"),
                "技术栈趋势"
            )
            
        return success
    except Exception as e:
        logger.exception(f"趋势可视化过程中发生错误: {e}")
        return False

def _create_pie_chart(stats_file, save_path, title):
    """创建饼图（从文件读取）"""
    try:
        # 读取统计数据
        with open(stats_file, 'r', encoding='utf-8') as f:
            stats_data = json.load(f)
            
        plt.figure(figsize=(10, 8))
        
        # 提取数据
        labels = [item['name'] for item in stats_data['items']]
        values = [item['count'] for item in stats_data['items']]
        
        plt.pie(
            values, 
            labels=labels,
            autopct='%1.1f%%',
            shadow=True, 
            startangle=90
        )
        plt.axis('equal')  # 保证饼图是圆的
        plt.title(title)
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"饼图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建饼图时出错: {e}")
        return False

def _create_pie_chart_from_json(json_data, save_path, title):
    """创建饼图（直接从JSON数据）"""
    try:
        plt.figure(figsize=(10, 8))
        
        # 提取数据
        labels = [item['name'] for item in json_data['items']]
        values = [item['count'] for item in json_data['items']]
        
        plt.pie(
            values, 
            labels=labels,
            autopct='%1.1f%%',
            shadow=True, 
            startangle=90
        )
        plt.axis('equal')  # 保证饼图是圆的
        plt.title(title)
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"饼图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建饼图时出错: {e}")
        return False

def _create_horizontal_bar(stats_file, save_path, title):
    """创建水平条形图（从文件读取）"""
    try:
        # 读取统计数据
        with open(stats_file, 'r', encoding='utf-8') as f:
            stats_data = json.load(f)
            
        plt.figure(figsize=(12, 8))
        
        # 提取数据
        labels = [item['name'] for item in stats_data['items']]
        values = [item['count'] for item in stats_data['items']]
        
        # 反转顺序，让最高的显示在顶部
        labels.reverse()
        values.reverse()
        
        plt.barh(labels, values)
        plt.xlabel('项目数量')
        plt.title(title)
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"水平条形图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建水平条形图时出错: {e}")
        return False

def _create_horizontal_bar_from_json(json_data, save_path, title):
    """创建水平条形图（直接从JSON数据）"""
    try:
        plt.figure(figsize=(12, 8))
        
        # 提取数据
        labels = [item['name'] for item in json_data['items']]
        values = [item['count'] for item in json_data['items']]
        
        # 反转顺序，让最高的显示在顶部
        labels.reverse()
        values.reverse()
        
        plt.barh(labels, values)
        plt.xlabel('项目数量')
        plt.title(title)
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"水平条形图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建水平条形图时出错: {e}")
        return False

def _create_line_chart(stats_file, save_path, title):
    """创建折线图（从文件读取）"""
    try:
        # 读取统计数据
        with open(stats_file, 'r', encoding='utf-8') as f:
            stats_data = json.load(f)
            
        plt.figure(figsize=(15, 8))
        
        # 提取数据
        months = [item['month'] for item in stats_data['data']]
        counts = [item['count'] for item in stats_data['data']]
        
        plt.plot(months, counts, marker='o')
        plt.xticks(rotation=45)
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.xlabel('年月')
        plt.ylabel('项目数量')
        plt.title(title)
        
        # 标记最高点
        max_index = counts.index(max(counts))
        plt.annotate(
            f'最高: {counts[max_index]}',
            xy=(months[max_index], counts[max_index]),
            xytext=(0, 20),
            textcoords='offset points',
            arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=.2')
        )
        
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"折线图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建折线图时出错: {e}")
        return False

def _create_line_chart_from_json(json_data, save_path, title):
    """创建折线图（直接从JSON数据）"""
    try:
        plt.figure(figsize=(15, 8))
        
        # 提取数据
        months = [item['month'] for item in json_data['data']]
        counts = [item['count'] for item in json_data['data']]
        
        plt.plot(months, counts, marker='o')
        plt.xticks(rotation=45)
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.xlabel('年月')
        plt.ylabel('项目数量')
        plt.title(title)
        
        # 标记最高点
        max_index = counts.index(max(counts))
        plt.annotate(
            f'最高: {counts[max_index]}',
            xy=(months[max_index], counts[max_index]),
            xytext=(0, 20),
            textcoords='offset points',
            arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=.2')
        )
        
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"折线图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建折线图时出错: {e}")
        return False

def _create_stacked_area(stats_file, save_path, title):
    """创建堆叠面积图（从文件读取）"""
    try:
        # 读取统计数据
        with open(stats_file, 'r', encoding='utf-8') as f:
            stats_data = json.load(f)
            
        plt.figure(figsize=(15, 8))
        
        # 提取数据
        df = pd.DataFrame(stats_data['data'])
        years = df['year'].unique()
        
        # 将数据转换为每个领域一行
        pivot_df = df.pivot(index='domain', columns='year', values='count').fillna(0)
        
        # 绘制堆叠面积图
        pivot_df.plot.area(figsize=(15, 8), alpha=0.7)
        
        plt.xlabel('年份')
        plt.ylabel('项目数量')
        plt.title(title)
        plt.grid(True, linestyle='--', alpha=0.3)
        plt.legend(title='领域')
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"堆叠面积图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建堆叠面积图时出错: {e}")
        return False

def _create_stacked_area_from_json(json_data, save_path, title):
    """创建堆叠面积图（直接从JSON数据）"""
    try:
        plt.figure(figsize=(15, 8))
        
        # 提取数据
        df = pd.DataFrame(json_data['data'])
        years = df['year'].unique()
        
        # 将数据转换为每个领域一行
        pivot_df = df.pivot(index='domain', columns='year', values='count').fillna(0)
        
        # 绘制堆叠面积图
        pivot_df.plot.area(figsize=(15, 8), alpha=0.7)
        
        plt.xlabel('年份')
        plt.ylabel('项目数量')
        plt.title(title)
        plt.grid(True, linestyle='--', alpha=0.3)
        plt.legend(title='领域')
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"堆叠面积图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建堆叠面积图时出错: {e}")
        return False

def _create_comparison_chart(stats_file, save_path, title):
    """创建对比图"""
    try:
        # 读取统计数据
        with open(stats_file, 'r', encoding='utf-8') as f:
            stats_data = json.load(f)
            
        plt.figure(figsize=(15, 8))
        
        # 提取数据
        years = [item['year'] for item in stats_data['data']]
        ai_counts = [item['ai_count'] for item in stats_data['data']]
        other_counts = [item['other_count'] for item in stats_data['data']]
        
        x = range(len(years))
        width = 0.35
        
        # 绘制条形图
        plt.bar([i - width/2 for i in x], ai_counts, width, label='AI项目')
        plt.bar([i + width/2 for i in x], other_counts, width, label='其他项目')
        
        # 添加百分比标签
        for i in x:
            total = ai_counts[i] + other_counts[i]
            if total > 0:
                ai_percentage = ai_counts[i] / total * 100
                plt.text(i - width/2, ai_counts[i] + 1, f'{ai_percentage:.1f}%', 
                         ha='center', va='bottom')
        
        plt.xlabel('年份')
        plt.ylabel('项目数量')
        plt.title(title)
        plt.xticks(x, years)
        plt.legend()
        plt.grid(True, linestyle='--', alpha=0.3, axis='y')
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"对比图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建对比图时出错: {e}")
        return False

def _create_comparison_chart_from_json(json_data, save_path, title):
    """创建对比图（直接从JSON数据）"""
    try:
        plt.figure(figsize=(15, 8))
        
        # 提取数据
        years = [item['year'] for item in json_data['data']]
        ai_counts = [item['ai_count'] for item in json_data['data']]
        other_counts = [item['other_count'] for item in json_data['data']]
        
        x = range(len(years))
        width = 0.35
        
        # 绘制条形图
        plt.bar([i - width/2 for i in x], ai_counts, width, label='AI项目')
        plt.bar([i + width/2 for i in x], other_counts, width, label='其他项目')
        
        # 添加百分比标签
        for i in x:
            total = ai_counts[i] + other_counts[i]
            if total > 0:
                ai_percentage = ai_counts[i] / total * 100
                plt.text(i - width/2, ai_counts[i] + 1, f'{ai_percentage:.1f}%', 
                         ha='center', va='bottom')
        
        plt.xlabel('年份')
        plt.ylabel('项目数量')
        plt.title(title)
        plt.xticks(x, years)
        plt.legend()
        plt.grid(True, linestyle='--', alpha=0.3, axis='y')
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"对比图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建对比图时出错: {e}")
        return False

def _create_heatmap(stats_file, save_path, title):
    """创建热力图"""
    try:
        # 读取统计数据
        with open(stats_file, 'r', encoding='utf-8') as f:
            stats_data = json.load(f)
            
        # 提取数据
        df = pd.DataFrame(stats_data['data'])
        
        # 数据透视表
        pivot_df = df.pivot(index='tech', columns='year', values='count').fillna(0)
        
        plt.figure(figsize=(15, 10))
        
        # 绘制热力图
        im = plt.imshow(pivot_df.values, cmap='YlOrRd')
        
        # 添加颜色条
        plt.colorbar(im, label='项目数量')
        
        # 设置坐标轴
        plt.xticks(range(len(pivot_df.columns)), pivot_df.columns)
        plt.yticks(range(len(pivot_df.index)), pivot_df.index)
        
        plt.title(title)
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"热力图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建热力图时出错: {e}")
        return False

def _create_heatmap_from_json(json_data, save_path, title):
    """创建热力图（直接从JSON数据）"""
    try:
        # 提取数据
        df = pd.DataFrame(json_data['data'])
        
        # 数据透视表
        pivot_df = df.pivot(index='tech', columns='year', values='count').fillna(0)
        
        plt.figure(figsize=(15, 10))
        
        # 绘制热力图
        im = plt.imshow(pivot_df.values, cmap='YlOrRd')
        
        # 添加颜色条
        plt.colorbar(im, label='项目数量')
        
        # 设置坐标轴
        plt.xticks(range(len(pivot_df.columns)), pivot_df.columns)
        plt.yticks(range(len(pivot_df.index)), pivot_df.index)
        
        plt.title(title)
        plt.tight_layout()
        
        # 保存图片
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        logger.info(f"热力图已保存至: {save_path}")
        
        return True
    except Exception as e:
        logger.exception(f"创建热力图时出错: {e}")
        return False

# 测试代码
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 获取最新批次并进行可视化
    result = visualize_data()
    
    if result:
        print("\n✅ 可视化成功!")
    else:
        print("\n❌ 可视化失败!\n") 