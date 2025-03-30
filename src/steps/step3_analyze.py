# Add imports at the top
from src.steps.step3_analyze import analyze_projects

# Add this new function to your cli.py file
def analyze_data(args):
    """执行项目分析步骤"""
    try:
        batch_id = args.batch_id
        result = analyze_projects(batch_id)
        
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

# Update the main function to add the analyze command
def main():
    """CLI主入口"""
    parser = argparse.ArgumentParser(description='中国独立开发者洞察 - 数据处理工具')
    subparsers = parser.add_subparsers(dest='command', help='子命令')
    
    # list命令 - 列出所有批次
    list_parser = subparsers.add_parser('list', help='列出所有数据批次')
    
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
    
    # pipeline命令 - 执行完整流水线
    pipeline_parser = subparsers.add_parser('pipeline', help='执行完整数据处理流水线')
    pipeline_parser.add_argument('--force-new', action='store_true', help='强制创建新批次')
    
    args = parser.parse_args()
    
    # 根据子命令调用相应的函数
    if args.command == 'list':
        return list_batches(args)
    elif args.command == 'fetch':
        return fetch_data(args)
    elif args.command == 'parse':
        return parse_data(args)
    elif args.command == 'analyze':
        return analyze_data(args)
    elif args.command == 'pipeline':
        return run_pipeline(args)
    else:
        parser.print_help()
        return 0