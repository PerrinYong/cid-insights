#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
步骤5: 生成LLM分析报告
基于统计数据生成描述性分析报告
"""

import os
import logging
from pathlib import Path
from src.analysis.report_generator import ReportGenerator
from src.config.settings import BatchManager, DATA_DIR

# 配置日志
logger = logging.getLogger(__name__)

def generate_llm_reports(batch_id=None, report_type="all", disable_proxy=True):
    """
    生成LLM分析报告
    
    Args:
        batch_id: 批次ID，默认为None（使用最新批次）
        report_type: 报告类型，可选 "tag", "trend", "all"，默认为 "all"
        disable_proxy: 是否禁用代理，默认为True
    
    Returns:
        dict or None: 成功返回包含报告信息的字典，失败返回None
    """
    logger.info(f"开始生成{report_type} LLM分析报告...")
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
        
        # 创建报告生成器
        report_generator = ReportGenerator(batch_dir, disable_proxy=disable_proxy)
        generated_reports = []
        
        # 检查必要的统计数据文件是否存在
        stats_dir = os.path.join(batch_dir, "stats")
        tag_stats_file = os.path.join(stats_dir, "tag_analysis_stats.json")
        trend_stats_file = os.path.join(stats_dir, "trend_analysis_stats.json")
        
        # 根据报告类型检查必要的文件
        if (report_type == "all" or report_type == "tag") and not os.path.exists(tag_stats_file):
            logger.error(f"标签分析统计数据文件不存在: {tag_stats_file}，请先运行步骤4生成统计数据")
            return None
            
        if (report_type == "all" or report_type == "trend") and not os.path.exists(trend_stats_file):
            logger.error(f"趋势分析统计数据文件不存在: {trend_stats_file}，请先运行步骤4生成统计数据")
            return None
        
        # 根据报告类型生成不同的报告
        if report_type == "all" or report_type == "comprehensive":
            logger.info(f"生成综合分析报告...")
            # 跳过统计数据生成，直接使用已有文件
            report_result = report_generator.generate_comprehensive_report(skip_stats_generation=True)
            if report_result:
                logger.info(f"综合分析报告生成成功")
                generated_reports = report_result["reports"]
            else:
                logger.error(f"综合分析报告生成失败")
                return None
        
        elif report_type == "tag":
            logger.info(f"生成标签分析报告...")
            # 跳过统计数据生成，直接使用已有文件
            report_path = report_generator.generate_tag_analysis_report(force_recompute_stats=False)
            if report_path:
                logger.info(f"标签分析报告生成成功: {report_path}")
                generated_reports.append(("标签分析报告", report_path))
            else:
                logger.error(f"标签分析报告生成失败")
                return None
                
        elif report_type == "trend":
            logger.info(f"生成趋势分析报告...")
            # 跳过统计数据生成，直接使用已有文件
            report_path = report_generator.generate_trend_analysis_report(force_recompute_stats=False)
            if report_path:
                logger.info(f"趋势分析报告生成成功: {report_path}")
                generated_reports.append(("趋势分析报告", report_path))
            else:
                logger.error(f"趋势分析报告生成失败")
                return None
        
        # 更新批次状态
        BatchManager.update_batch_status(batch_id, "reported", "report")
        
        # 返回报告信息和批次ID
        return {
            "batch_id": batch_id,
            "reports": generated_reports
        }
        
    except Exception as e:
        logger.exception(f"生成LLM报告时出错: {e}")
        return None

def generate_tag_report(batch_id=None, disable_proxy=True):
    """生成标签分析报告"""
    return generate_llm_reports(batch_id, "tag", disable_proxy)

def generate_trend_report(batch_id=None, disable_proxy=True):
    """生成趋势分析报告"""
    return generate_llm_reports(batch_id, "trend", disable_proxy)

def generate_comprehensive_report(batch_id=None, disable_proxy=True):
    """生成综合分析报告"""
    return generate_llm_reports(batch_id, "all", disable_proxy)

# 测试代码
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 获取最新批次并生成报告
    result = generate_comprehensive_report(disable_proxy=False)  # 如果需要使用代理，设置为False
    
    if result:
        print(f"\n✅ LLM报告生成成功! 批次ID: {result['batch_id']}")
        for report_name, report_path in result['reports']:
            print(f"{report_name}: {report_path}")
    else:
        print("\n❌ LLM报告生成失败!\n")
