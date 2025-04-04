import logging
import os
import sys
from src.config.settings import BatchManager, LOG_LEVEL
from src.analysis.project_analyzer import ProjectAnalyzer

# 配置日志
logger = logging.getLogger(__name__)

def analyze_projects(batch_id=None, debug_mode=False):
    """
    分析指定批次的项目数据
    
    Args:
        batch_id: 批次ID，如果为None则使用最新批次
        debug_mode: 启用调试模式，只处理部分项目
        
    Returns:
        str or False: 成功返回批次ID，失败返回False
    """
    try:
        # 如果未提供batch_id，使用最新批次
        if batch_id is None:
            try:
                batch_id = BatchManager.get_latest_batch_id()
                logger.info(f"未提供批次ID，使用最新批次: {batch_id}")
            except FileNotFoundError:
                logger.error("未找到有效批次，请先运行爬取和解析数据步骤")
                print("\n❌ 错误: 未找到有效数据批次，请先执行爬取和解析数据步骤\n")
                return False
        
        # 创建分析器
        analyzer = ProjectAnalyzer(batch_id)
        
        # 执行分析
        if debug_mode:
            logger.info(f"启用调试模式，开始分析批次 {batch_id} 的项目数据(仅限前50个)...")
            result = analyzer.analyze_all_projects(debug_mode=True, debug_limit=55)
        else:
            logger.info(f"开始分析批次 {batch_id} 的项目数据...")
            result = analyzer.analyze_all_projects()
            
        if result:
            BatchManager.update_batch_status(batch_id, "analyzed", "analyze")
            logger.info(f"批次 {batch_id} 的项目分析成功完成")
            return batch_id
        else:
            BatchManager.update_batch_status(batch_id, "failed_analysis", None)
            logger.error(f"批次 {batch_id} 的项目分析失败")
            return False
            
    except Exception as e:
        logger.exception(f"项目分析过程中发生错误: {e}")
        if batch_id:
            BatchManager.update_batch_status(batch_id, "failed_analysis", None)
        return False