import logging
import os
import sys

from src.config.settings import BatchManager, LOG_LEVEL
from src.extraction.parsers import ReadmeParser

# 配置日志
logger = logging.getLogger(__name__)

def parse_readme_files(batch_id=None):
    """
    解析指定批次的README文件并生成CSV
    
    Args:
        batch_id: 批次ID，如果为None则使用最新批次
    
    Returns:
        str or False: 操作成功返回批次ID，失败返回False
    """
    try:
        # 在parse_readme_files函数中添加
        if batch_id is None:
            try:
                batch_id = BatchManager.get_latest_batch_id()
                logger.info(f"未提供批次ID，使用最新批次: {batch_id}")
            except FileNotFoundError:
                logger.error("未找到有效批次，请先运行爬取数据步骤")
                print("\n❌ 错误: 未找到有效数据批次，请先执行爬取数据步骤\n")
                return False
                
        # 获取批次的raw和parsed目录
        raw_dir = BatchManager.get_raw_dir(batch_id)
        parsed_dir = BatchManager.get_parsed_dir(batch_id)
        
        # 定义要处理的README文件
        readme_files = {
            "README.md": "独立开发（一般人员）.csv",
            "README-Programmer-Edition.md": "独立开发（程序员）.csv"
        }
        
        success = False
        for readme_file, output_csv in readme_files.items():
            input_path = os.path.join(raw_dir, readme_file)
            output_path = os.path.join(parsed_dir, output_csv)
            failed_lines_path = os.path.join(parsed_dir, f"{readme_file}_failed_lines.txt")
            
            if os.path.exists(input_path):
                logger.info(f"开始解析文件: {input_path}")
                
                parser = ReadmeParser()
                if parser.parse_file(input_path):
                    # 确保目录存在
                    os.makedirs(os.path.dirname(output_path), exist_ok=True)
                    
                    parser.export_to_csv(output_path)
                    parser.export_failed_lines(failed_lines_path)
                    logger.info(f"成功解析 {readme_file} 并导出到 {output_path}")
                    success = True
                else:
                    logger.error(f"解析 {readme_file} 失败")
            else:
                logger.warning(f"文件不存在: {input_path}")
        
        # 更新批次状态
        if success:
            BatchManager.update_batch_status(batch_id, "parsed", "parse")
            logger.info(f"批次 {batch_id} 的解析操作成功完成")
            return batch_id
        else:
            BatchManager.update_batch_status(batch_id, "failed_parsing", None)
            logger.error(f"批次 {batch_id} 的解析操作失败")
            return False
            
    except Exception as e:
        logger.exception(f"解析过程中发生错误: {e}")
        if batch_id:
            BatchManager.update_batch_status(batch_id, "failed_parsing", None)
        return False