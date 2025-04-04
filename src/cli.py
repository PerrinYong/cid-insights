import sys
import argparse
import logging
import os

from src.config.settings import BatchManager, LOG_LEVEL
from src.steps.step1_fetch import fetch_and_save_files
from src.steps.step2_parse import parse_readme_files
from src.steps.step3_analyze import analyze_projects
from src.steps.step4_statistics import generate_statistics, generate_tag_statistics, generate_trend_statistics, generate_all_statistics
from src.steps.step5_visualize import visualize_data
from src.steps.run_pipeline import run_full_pipeline
# Import the LLM report generator function - needs to be added or properly imported
from src.steps.step6_llmreport import generate_llm_reports

# 配置日志
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

def list_batches(args):
    """列出所有批次"""
    try:
        batches = BatchManager.list_batches()
        
        if not batches:
            print("没有找到任何数据批次。")
            return 0
            
        print(f"\n找到 {len(batches)} 个数据批次:")
        print("-" * 80)
        print(f"{'批次ID':20} | {'创建时间':25} | {'状态':<15}")
        print("-" * 80)
        
        for batch in batches:
            print(f"{batch['id']:20} | {batch['created_at']:25} | {batch['status']:<15}")
            
        print("-" * 80)
        print("\n使用 '--batch-id BATCH_ID' 参数指定要处理的批次\n")
        return 0
    except Exception as e:
        logger.exception(f"列出批次时出错: {e}")
        return 1

def fetch_data(args):
    """执行数据爬取步骤"""
    try:
        batch_id = args.batch_id
        disable_proxy = not args.use_proxy
        
        result = fetch_and_save_files(batch_id, disable_proxy)
        
        if result:
            print(f"\n✅ 数据爬取成功! 批次ID: {result}")
            print(f"原始数据保存在: {BatchManager.get_raw_dir(result)}\n")
            return 0
        else:
            print("\n❌ 数据爬取失败!\n")
            return 1
    except Exception as e:
        logger.exception(f"数据爬取时出错: {e}")
        return 1

def parse_data(args):
    """执行数据解析步骤"""
    try:
        batch_id = args.batch_id
        result = parse_readme_files(batch_id)
        
        if result:
            print(f"\n✅ 数据解析成功! 批次ID: {result}")
            print(f"解析数据保存在: {BatchManager.get_parsed_dir(result)}\n")
            return 0
        else:
            print("\n❌ 数据解析失败!\n")
            return 1
    except Exception as e:
        logger.exception(f"数据解析时出错: {e}")
        return 1

def analyze_data(args):
    """执行项目分析步骤"""
    try:
        batch_id = args.batch_id
        debug_mode = args.debug
        result = analyze_projects(batch_id, debug_mode)
        
        if result:
            print(f"\n✅ 项目分析成功! 批次ID: {result}")
            print(f"分析结果保存在: {os.path.join(BatchManager.get_batch_dir(result), 'analysis')}\n")
            return 0
        else:
            print("\n❌ 项目分析失败!\n")
            return 1
    except Exception as e:
        logger.exception(f"项目分析时出错: {e}")
        return 1

def generate_statistics_command(args):
    """执行统计数据生成步骤"""
    try:
        batch_id = args.batch_id
        
        # 确定统计类型
        if args.all:
            stats_type = "all"
        elif args.tag:
            stats_type = "tag"
        elif args.trend:
            stats_type = "trend"
        else:
            # 默认生成所有统计数据
            stats_type = "all"
            
        # 调用统计数据生成函数
        print(f"正在生成{stats_type}统计数据...")
        result = generate_statistics(batch_id, stats_type, force_recompute=True)
        
        if result:
            print(f"\n✅ 统计数据生成成功! 批次ID: {result['batch_id']}")
            for stats_type, stats_path in result['stats'].items():
                print(f"{stats_type}: {stats_path}")
            return 0
        else:
            print("\n❌ 统计数据生成失败!\n")
            return 1
    except Exception as e:
        logger.exception(f"生成统计数据时出错: {e}")
        return 1

def visualize_data_command(args):
    """执行数据可视化分析步骤"""
    try:
        batch_id = args.batch_id
        result = visualize_data(batch_id)
        
        if result:
            print(f"\n✅ 可视化分析成功!")
            print(f"可视化结果保存在: {os.path.join(BatchManager.get_batch_dir(batch_id), 'visualization')}\n")
            return 0
        else:
            print("\n❌ 可视化分析失败!\n")
            return 1
    except Exception as e:
        logger.exception(f"数据可视化分析时出错: {e}")
        return 1

def generate_llm_reports_command(args):
    """执行LLM报告生成步骤"""
    try:
        batch_id = args.batch_id
        use_proxy = args.use_proxy
        
        # 确定报告类型
        if args.all:
            report_type = "all"
        elif args.tag:
            report_type = "tag"
        elif args.trend:
            report_type = "trend"
        else:
            # 默认生成综合报告
            report_type = "all"
            
        # 调用报告生成函数
        print(f"正在生成{report_type} LLM分析报告...")
        # 注意: 需要确保 generate_llm_reports 函数被正确导入
        result = generate_llm_reports(batch_id, report_type, not use_proxy)
        
        if result:
            print(f"\n✅ LLM报告生成成功! 批次ID: {result['batch_id']}")
            for report_name, report_path in result['reports']:
                print(f"{report_name}: {report_path}")
            return 0
        else:
            print("\n❌ LLM报告生成失败!\n")
            return 1
    except Exception as e:
        logger.exception(f"生成LLM报告时出错: {e}")
        return 1

def run_pipeline_command(args):
    """执行完整数据处理流水线"""
    try:
        # 获取参数
        force_new_batch = args.force_new
        include_visualization = not args.no_visualization
        include_reports = args.include_reports
        disable_proxy = not args.use_proxy
        debug_mode = args.debug
        
        result = run_full_pipeline(
            force_new_batch=force_new_batch,
            include_visualization=include_visualization,
            include_reports=include_reports,
            disable_proxy=disable_proxy,
            debug_mode=debug_mode
        )
        
        if result:
            print(f"\n✅ 数据处理流水线执行成功! 批次ID: {result}")
            print(f"原始数据: {BatchManager.get_raw_dir(result)}")
            print(f"解析数据: {BatchManager.get_parsed_dir(result)}")
            print(f"分析数据: {os.path.join(BatchManager.get_batch_dir(result), 'analysis')}")
            
            if include_visualization:
                print(f"可视化结果: {os.path.join(BatchManager.get_batch_dir(result), 'visualization')}")
                
            if include_reports:
                print(f"分析报告: {os.path.join(BatchManager.get_batch_dir(result), 'reports')}")
                
            print("")
            return 0
        else:
            print("\n❌ 数据处理流水线执行失败!\n")
            return 1
    except Exception as e:
        logger.exception(f"执行流水线时出错: {e}")
        return 1

def main():
    """CLI主入口"""
    logger.info("开始执行CLI主入口")
    
    parser = argparse.ArgumentParser(description='中国独立开发者洞察 - 数据处理工具')
    subparsers = parser.add_subparsers(dest='command', help='子命令')
    
    # list命令 - 列出所有批次
    subparsers.add_parser('list', help='列出所有数据批次')
    
    # fetch命令 - 爬取数据
    fetch_parser = subparsers.add_parser('fetch', help='从GitHub爬取数据')
    fetch_parser.add_argument('--batch-id', help='指定批次ID（不指定则创建新批次）')
    fetch_parser.add_argument('--use-proxy', action='store_true', help='使用系统代理设置')
    
    # parse命令 - 解析数据
    parse_parser = subparsers.add_parser('parse', help='解析README文件并生成CSV')
    parse_parser.add_argument('--batch-id', default=None, help='指定批次ID（不指定则使用最新批次）')
    
    # analyze命令 - 分析项目
    analyze_parser = subparsers.add_parser('analyze', help='使用AI分析项目数据')
    analyze_parser.add_argument('--batch-id', default=None, help='指定批次ID（不指定则使用最新批次）')
    analyze_parser.add_argument('--debug', action='store_true', help='调试模式，仅处理前50个项目')

    # statistics命令 - 生成统计数据
    stats_parser = subparsers.add_parser('statistics', help='生成统计数据')
    stats_parser.add_argument('--batch-id', default=None, help='指定批次ID（不指定则使用最新批次）')
    stats_parser.add_argument('--tag', action='store_true', help='只生成标签分析统计数据')
    stats_parser.add_argument('--trend', action='store_true', help='只生成趋势分析统计数据')
    stats_parser.add_argument('--all', action='store_true', help='生成所有统计数据')
    
    # visualize命令 - 可视化分析
    visualize_parser = subparsers.add_parser('visualize', help='执行数据可视化分析')
    visualize_parser.add_argument('--batch-id', default=None, help='指定批次ID（不指定则使用最新批次）')
    
    # llmreport命令 - 生成LLM分析报告
    llmreport_parser = subparsers.add_parser('llmreport', help='生成LLM分析报告')
    llmreport_parser.add_argument('--batch-id', default=None, help='指定批次ID（不指定则使用最新批次）')
    llmreport_parser.add_argument('--tag', action='store_true', help='生成标签分析报告')
    llmreport_parser.add_argument('--trend', action='store_true', help='生成趋势分析报告')
    llmreport_parser.add_argument('--all', action='store_true', help='生成综合分析报告')
    llmreport_parser.add_argument('--use-proxy', action='store_true', help='使用系统代理设置')
    
    # pipeline命令 - 执行完整流水线
    pipeline_parser = subparsers.add_parser('pipeline', help='执行完整数据处理流水线')
    pipeline_parser.add_argument('--force-new', action='store_true', help='强制创建新批次')
    pipeline_parser.add_argument('--no-visualization', action='store_true', help='不执行可视化分析步骤')
    pipeline_parser.add_argument('--include-reports', action='store_true', help='包含报告生成步骤')
    pipeline_parser.add_argument('--use-proxy', action='store_true', help='使用系统代理设置')
    pipeline_parser.add_argument('--debug', action='store_true', help='调试模式，仅处理部分数据')
    
    args = parser.parse_args()
 
    if not args.command:
        parser.print_help()
        return 0

    logger.info(f"执行命令: {args.command}")

    # 根据子命令调用相应的函数
    if args.command == 'list':
        return list_batches(args)
    elif args.command == 'fetch':
        return fetch_data(args)
    elif args.command == 'parse':
        return parse_data(args)
    elif args.command == 'analyze':
        return analyze_data(args)
    elif args.command == 'statistics':
        return generate_statistics_command(args)
    elif args.command == 'visualize':
        return visualize_data_command(args)
    elif args.command == 'llmreport':
        return generate_llm_reports_command(args)
    elif args.command == 'pipeline':
        return run_pipeline_command(args)
    else:
        parser.print_help()
        return 0