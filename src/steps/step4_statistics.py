#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
步骤4: 生成统计数据
生成数据分析所需的统计信息并保存到文件
"""

import os
import logging
from pathlib import Path
from src.analysis.statistics_generator import StatisticsGenerator
from src.config.settings import BatchManager, DATA_DIR
import pandas as pd
from collections import Counter

# 配置日志
logger = logging.getLogger(__name__)

def generate_statistics(batch_id=None, stats_type="all", force_recompute=True):
    """
    生成统计数据
    
    Args:
        batch_id: 批次ID，默认为None（使用最新批次）
        stats_type: 统计类型，可选 "tag", "trend", "all"，默认为 "all"
        force_recompute: 是否强制重新计算统计数据
    
    Returns:
        dict or None: 成功返回包含统计数据信息的字典，失败返回None
    """
    logger.info(f"开始生成{stats_type}统计数据...")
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
        
        # 创建统计生成器
        statistics_generator = StatisticsGenerator(batch_dir)
        generated_stats = {}
        
        # 根据统计类型生成不同的统计数据
        if stats_type == "all" or stats_type == "tag":
            logger.info("生成标签分析统计数据...")
            tag_stats = statistics_generator.generate_tag_analysis_statistics(force_recompute=force_recompute)
            if tag_stats:
                logger.info(f"标签分析统计数据生成成功: {tag_stats}")
                generated_stats["tag_stats"] = tag_stats
            else:
                logger.error("标签分析统计数据生成失败")
                if stats_type == "tag":
                    return None  # 如果只生成标签统计数据但失败，则返回None
        
        if stats_type == "all" or stats_type == "trend":
            logger.info("生成趋势分析统计数据...")
            trend_stats = statistics_generator.generate_trend_analysis_statistics(force_recompute=force_recompute)
            if trend_stats:
                logger.info(f"趋势分析统计数据生成成功: {trend_stats}")
                generated_stats["trend_stats"] = trend_stats
            else:
                logger.error("趋势分析统计数据生成失败")
                if stats_type == "trend":
                    return None  # 如果只生成趋势统计数据但失败，则返回None
        
        # 更新批次状态
        BatchManager.update_batch_status(batch_id, "statistics_generated", "statistics")
        
        # 返回统计数据信息和批次ID
        return {
            "batch_id": batch_id,
            "stats": generated_stats
        }
        
    except Exception as e:
        logger.exception(f"生成统计数据时出错: {e}")
        return None

def generate_tag_statistics(batch_id=None, force_recompute=False):
    """生成标签分析统计数据"""
    return generate_statistics(batch_id, "tag", force_recompute)

def generate_trend_statistics(batch_id=None, force_recompute=False):
    """生成趋势分析统计数据"""
    return generate_statistics(batch_id, "trend", force_recompute)

def generate_all_statistics(batch_id=None, force_recompute=False):
    """生成所有统计数据"""
    return generate_statistics(batch_id, "all", force_recompute)

# 测试代码
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 获取最新批次并生成统计数据
    result = generate_all_statistics()
    
    if result:
        print(f"\n✅ 统计数据生成成功! 批次ID: {result['batch_id']}")
        for stats_type, stats_path in result['stats'].items():
            print(f"{stats_type}: {stats_path}")
    else:
        print("\n❌ 统计数据生成失败!\n") 