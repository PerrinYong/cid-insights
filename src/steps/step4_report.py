#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
步骤4: 生成分析报告
根据分析结果生成深度分析报告
"""

import os
import logging
from pathlib import Path
from src.analysis.report_generator import ReportGenerator
from src.config.settings import BatchManager, DATA_DIR

# 配置日志
logger = logging.getLogger(__name__)

def generate_report(batch_id=None, report_type="all"):
    """
    生成分析报告
    
    Args:
        batch_id: 批次ID，默认为None（使用最新批次）
        report_type: 报告类型，可选 "tag", "trend", "all"，默认为 "all"
    
    Returns:
        dict or None: 成功返回包含报告信息的字典，失败返回None
    """
    logger.info(f"开始生成{report_type}分析报告...")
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
        
        logger.info(f"批次目录: {batch_dir}")

        
        # 创建报告生成器
        report_generator = ReportGenerator(batch_dir)
        generated_reports = []
        
        # 步骤1: 生成统计数据
        logger.info(f"步骤1: 开始生成统计数据... 批次: {batch_id}")
        
        if report_type == "all" or report_type == "comprehensive" or report_type == "tag":
            logger.info("生成标签分析统计数据...")
            tag_stats = report_generator.generate_tag_analysis_statistics()
            if not tag_stats:
                logger.error("标签分析统计数据生成失败")
                if report_type == "tag":
                    return None  # 如果只生成标签报告但失败了，则直接返回
        
        if report_type == "all" or report_type == "comprehensive" or report_type == "trend":
            logger.info("生成趋势分析统计数据...")
            trend_stats = report_generator.generate_trend_analysis_statistics()
            if not trend_stats:
                logger.error("趋势分析统计数据生成失败")
                if report_type == "trend":
                    return None  # 如果只生成趋势报告但失败了，则直接返回
        
        # 步骤2: 生成LLM分析报告
        logger.info(f"步骤2: 开始生成LLM分析报告... 批次: {batch_id}")
        
        # 根据报告类型生成不同的报告
        if report_type == "all" or report_type == "comprehensive":
            logger.info(f"生成综合分析报告...")
            report_result = report_generator.generate_comprehensive_report()
            if report_result:
                logger.info(f"综合分析报告生成成功")
                generated_reports = report_result["reports"]
            else:
                logger.error(f"综合分析报告生成失败")
                return None
        
        elif report_type == "tag":
            logger.info(f"生成标签分析报告...")
            report_path = report_generator.generate_tag_analysis_report()
            if report_path:
                logger.info(f"标签分析报告生成成功: {report_path}")
                generated_reports.append(("标签分析报告", report_path))
            else:
                logger.error(f"标签分析报告生成失败")
                return None
                
        elif report_type == "trend":
            logger.info(f"生成趋势分析报告...")
            report_path = report_generator.generate_trend_analysis_report()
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
        logger.exception(f"生成报告时出错: {e}")
        return None

def generate_tag_report(batch_id=None):
    """生成标签分析报告"""
    return generate_report(batch_id, "tag")

def generate_trend_report(batch_id=None):
    """生成趋势分析报告"""
    return generate_report(batch_id, "trend")

def generate_comprehensive_report(batch_id=None):
    """生成综合分析报告"""
    return generate_report(batch_id, "all")

# 测试代码
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 获取最新批次并生成报告
    result = generate_comprehensive_report()
    
    if result:
        print(f"\n✅ 报告生成成功! 批次ID: {result['batch_id']}")
        for report_name, report_path in result['reports']:
            print(f"{report_name}: {report_path}")
    else:
        print("\n❌ 报告生成失败!\n") 