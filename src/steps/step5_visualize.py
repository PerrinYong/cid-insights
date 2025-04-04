#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
步骤5: 可视化统计数据
使用步骤4生成的统计数据文件进行可视化展示
"""

import os
import logging
from src.config.settings import BatchManager
from src.visualization.visualizer import Visualizer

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
        batch_id = os.path.basename(batch_dir)
        logger.info(f"批次目录: {batch_dir}")
        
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
        
        # 创建可视化生成器并生成可视化
        visualizer = Visualizer(stats_dir, visualization_dir)
        results = visualizer.generate_all_visualizations()
        
        # 检查结果
        if not results:
            logger.error("可视化生成失败或没有可视化结果")
            print("\n❌ 可视化生成失败或没有可视化结果\n")
            return False
        
        # 成功生成的可视化数量
        success_count = sum(1 for v in results.values() if v is not None)
        if success_count > 0:
            # 更新批次状态
            BatchManager.update_batch_status(batch_id, "visualized", "visualize")
            logger.info(f"可视化分析完成! 成功生成{success_count}个可视化。结果保存在: {visualization_dir}")
            print(f"\n✅ 可视化分析完成! 成功生成{success_count}个可视化。结果保存在: {visualization_dir}\n")
            return True
        else:
            logger.error("所有可视化生成失败")
            print("\n❌ 所有可视化生成失败\n")
            return False
        
    except Exception as e:
        logger.exception(f"可视化分析过程中发生错误: {e}")
        print(f"\n❌ 可视化分析错误: {str(e)}\n")
        if batch_id:
            BatchManager.update_batch_status(batch_id, "failed_visualization", None)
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
