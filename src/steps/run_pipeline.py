import logging
import os
import sys
import time
from datetime import datetime

from src.config.settings import BatchManager, LOG_LEVEL
from src.steps.step1_fetch import fetch_and_save_files
from src.steps.step2_parse import parse_readme_files
from src.steps.step3_analyze import analyze_projects

# 配置日志
logger = logging.getLogger(__name__)

def run_full_pipeline(force_new_batch=False):
    """
    运行完整数据处理流水线
    
    Args:
        force_new_batch: 是否强制创建新批次
    
    Returns:
        str or False: 成功返回批次ID，失败返回False
    """
    # 设置日志文件
    log_filename = f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    file_handler = logging.FileHandler(log_filename)
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    logger.addHandler(file_handler)
    
    start_time = time.time()
    logger.info("开始执行完整数据处理流水线...")
    
    try:
        # 处理批次ID
        batch_id = None
        if not force_new_batch:
            try:
                latest_id = BatchManager.get_latest_batch_id()
                metadata = BatchManager.get_batch_metadata(latest_id)
                
                if "fetch" in metadata.get("steps_completed", []) and "parse" not in metadata.get("steps_completed", []):
                    batch_id = latest_id
                    logger.info(f"检测到有未完成处理的批次 {batch_id}，将继续使用该批次")
            except Exception:
                pass
        
        # 步骤1: 从GitHub获取数据
        logger.info("步骤1: 从GitHub获取数据...")
        batch_id = fetch_and_save_files(batch_id, disable_proxy=True)
        if not batch_id:
            logger.error("步骤1失败: 无法从GitHub获取数据，中止流程")
            return False
            
        # 步骤2: 解析README文件并生成CSV
        logger.info(f"步骤2: 解析README文件并生成CSV，使用批次: {batch_id}...")
        if not parse_readme_files(batch_id):
            logger.error("步骤2失败: 解析README文件失败，中止流程")
            return False
        
        # 步骤3: AI分析项目数据
        logger.info(f"步骤3: AI分析项目数据，使用批次: {batch_id}...")
        analyze_result = analyze_projects(batch_id)
        if not analyze_result:
            logger.error("步骤3失败: AI分析项目数据失败，但流程可继续")
            # 这里我们允许分析失败但继续执行流程
        
        # 完成所有步骤
        end_time = time.time()
        duration = end_time - start_time
        
        logger.info(f"数据处理流水线执行完成! 总耗时: {duration:.2f}秒")
        logger.info(f"批次ID: {batch_id}")
        logger.info(f"原始数据: {BatchManager.get_raw_dir(batch_id)}")
        logger.info(f"解析数据: {BatchManager.get_parsed_dir(batch_id)}")
        logger.info(f"分析数据: {os.path.join(BatchManager.get_batch_dir(batch_id), 'analysis')}")
        
        # 更新批次状态为已完成
        BatchManager.update_batch_status(batch_id, "completed", None)
        
        # 清理日志处理器
        logger.removeHandler(file_handler)
        
        return batch_id
        
    except Exception as e:
        logger.exception(f"执行流水线时发生错误: {e}")
        return False