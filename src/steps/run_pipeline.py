import logging
import os
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

from src.config.settings import BatchManager
from src.steps.step1_fetch import fetch_and_save_files
from src.steps.step2_parse import parse_readme_files
from src.steps.step3_analyze import analyze_projects
from src.steps.step4_statistics import generate_all_statistics
from src.steps.step5_visualize import visualize_data
from src.steps.step5_llmreport import generate_llm_reports

# 配置日志
logger = logging.getLogger(__name__)

def run_full_pipeline(force_new_batch=False, include_visualization=True, include_statistics=True, include_reports=False, disable_proxy=True, debug_mode=False):
    """
    运行完整的数据处理流水线，包括抓取、解析、分析、报告生成和可视化
    
    Args:
        force_new_batch: 是否强制创建新批次，即使已有成功完成的批次
        include_visualization: 是否包含可视化分析步骤
        include_statistics: 是否包含统计数据生成步骤
        include_reports: 是否包含报告生成步骤
        disable_proxy: 是否禁用系统代理设置
        debug_mode: 是否使用调试模式运行分析步骤(仅分析部分数据)
        
    Returns:
        str or None: 成功返回批次ID，失败返回None
    """
    batch_id = None
    
    try:
        # 检查是否有最新批次且已经完成了所有步骤
        if not force_new_batch:
            try:
                latest_batch_id = BatchManager.get_latest_batch_id()
                metadata = BatchManager.get_batch_metadata(latest_batch_id)
                
                steps = ["fetch", "parse", "analyze"]
                if include_reports:
                    steps.append("report")
                if include_visualization:
                    steps.append("visualize")
                
                if all(step in metadata.get("steps_completed", []) for step in steps[:3]):
                    logger.info(f"发现最新批次 {latest_batch_id} 已完成所有必要步骤")
                    
                    # 如果需要报告但尚未完成，则运行报告生成步骤
                    if include_reports and "report" not in metadata.get("steps_completed", []):
                        logger.info(f"批次 {latest_batch_id} 尚未完成报告生成步骤，开始生成报告...")
                        if not generate_comprehensive_report(latest_batch_id):
                            logger.error(f"批次 {latest_batch_id} 报告生成失败")
                            # 注意：报告生成失败不会导致整个流水线失败
                    
                    # 如果需要可视化但尚未完成，则运行可视化步骤
                    if include_visualization and "visualize" not in metadata.get("steps_completed", []):
                        logger.info(f"批次 {latest_batch_id} 尚未完成可视化步骤，开始运行可视化...")
                        if not visualize_data(latest_batch_id):
                            logger.error(f"批次 {latest_batch_id} 可视化失败")
                            # 注意：可视化失败不会导致整个流水线失败
                    
                    return latest_batch_id
            except (FileNotFoundError, KeyError):
                logger.info("未找到有效的已完成批次，将创建新批次")
                
        # 步骤1: 抓取数据
        logger.info("开始数据爬取步骤...")
        batch_id = fetch_and_save_files(None, disable_proxy)
        
        if not batch_id:
            logger.error("数据爬取失败，流水线终止")
            return None
            
        # 步骤2: 解析数据
        logger.info(f"开始数据解析步骤，使用批次 {batch_id}...")
        if not parse_readme_files(batch_id):
            logger.error(f"数据解析失败，流水线终止，批次ID: {batch_id}")
            return None
            
        # 步骤3: 分析项目
        logger.info(f"开始项目分析步骤，使用批次 {batch_id}...")
        if not analyze_projects(batch_id, debug_mode):
            logger.error(f"项目分析失败，流水线终止，批次ID: {batch_id}")
            return None
            
        # 步骤4: 生成统计数据
        if include_statistics:
            print("Step 4: 生成统计数据...")
            stats_result = generate_all_statistics(batch_id)
            if not stats_result:
                logger.error("统计数据生成失败")
                print("\n❌ 统计数据生成失败\n")
                return None
            logger.info(f"统计数据生成成功: {stats_result}")
        
        # 步骤5: 生成分析报告
        if include_reports:
            print("Step 5: 生成分析报告...")
            report_result = generate_comprehensive_report(batch_id, disable_proxy)
            if not report_result:
                logger.error("分析报告生成失败")
                print("\n❌ 分析报告生成失败\n")
                return None
            logger.info(f"分析报告生成成功: {report_result}")
        
        # 更新批次状态为完成
        BatchManager.update_batch_status(batch_id, "completed")
        logger.info(f"数据处理流水线全部完成！批次ID: {batch_id}")
        
        return batch_id
        
    except Exception as e:
        logger.exception(f"运行流水线时出错: {e}")
        if batch_id:
            BatchManager.update_batch_status(batch_id, "failed")
        return None

# 直接运行测试
if __name__ == "__main__":
    # 设置日志级别
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # 运行流水线
    batch_id = run_full_pipeline(force_new_batch=False, include_reports=True, include_visualization=True)
    
    if batch_id:
        print(f"流水线成功完成，批次ID: {batch_id}")
    else:
        print("流水线执行失败")