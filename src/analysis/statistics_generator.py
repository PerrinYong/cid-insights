import os
import json
import logging
from pathlib import Path

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class StatisticsGenerator:
    """统计数据生成器，负责生成数据分析所需的统计信息并保存到文件"""
    
    def __init__(self, data_dir=None):
        """
        初始化统计数据生成器
        
        Args:
            data_dir: 数据目录，默认为None（使用最新数据）
        """
        from src.config.settings import BatchManager
        
        # 设置数据目录
        self.data_dir = data_dir or BatchManager.get_batch_dir()
        self.stats_dir = os.path.join(self.data_dir, "stats")
        
        logger.info(f"初始化统计数据生成器: data_dir={self.data_dir}")
        logger.info(f"统计数据目录: {self.stats_dir}")
        
        # 创建目录
        os.makedirs(self.stats_dir, exist_ok=True)
        
        # 统计数据文件路径
        self.tag_stats_data_file = os.path.join(self.stats_dir, "tag_analysis_stats.json")
        self.trend_stats_data_file = os.path.join(self.stats_dir, "trend_analysis_stats.json")
        self.tag_report_template = os.path.join(self.stats_dir, "tag_analysis_report_template.json")
        self.trend_report_template = os.path.join(self.stats_dir, "trend_analysis_report_template.json")
        
        logger.info(f"标签统计数据文件: {self.tag_stats_data_file}")
        logger.info(f"趋势统计数据文件: {self.trend_stats_data_file}")
            
    def _save_to_file(self, data, file_path, data_type="数据"):
        """保存数据到文件"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                if isinstance(data, str):
                    f.write(data)
                else:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(f"{data_type}已保存至: {file_path}")
            return True
        except Exception as e:
            logger.exception(f"保存{data_type}失败: {e}")
            return False
    
    def generate_tag_analysis_statistics(self, force_recompute=False):
        """
        生成标签分析的统计数据
        
        Args:
            force_recompute: 是否强制重新计算统计数据
            
        Returns:
            str or None: 成功返回统计数据文件路径，失败返回None
        """
        try:
            # 检查是否已存在统计数据且不需要强制重新计算
            logger.info(f"检查标签统计数据文件是否存在: {self.tag_stats_data_file}")
            if os.path.exists(self.tag_stats_data_file) and not force_recompute:
                logger.info(f"标签分析统计数据已存在: {self.tag_stats_data_file}")
                return self.tag_stats_data_file
                
            logger.info("开始生成标签分析统计数据...")
            
            # 获取分析目录下的CSV文件
            analysis_dir = os.path.join(self.data_dir, "analysis")
            dev_file = os.path.join(analysis_dir, "analyzed_独立开发（程序员）.csv")
            normal_file = os.path.join(analysis_dir, "analyzed_独立开发（一般人员）.csv")
            
            logger.info(f"分析目录: {analysis_dir}")
            logger.info(f"程序员数据文件: {dev_file}, 存在: {os.path.exists(dev_file)}")
            logger.info(f"一般人员数据文件: {normal_file}, 存在: {os.path.exists(normal_file)}")
            
            # 检查分析目录
            if not os.path.exists(analysis_dir):
                logger.error(f"分析目录不存在: {analysis_dir}")
                print(f"\n❌ 错误: 分析目录不存在: {analysis_dir}\n")
                return None
                
            # 检查文件是否存在
            dev_file_exists = os.path.exists(dev_file)
            normal_file_exists = os.path.exists(normal_file)
            
            if not dev_file_exists:
                logger.error(f"程序员分析文件不存在: {dev_file}")
            
            if not normal_file_exists:
                logger.error(f"一般人员分析文件不存在: {normal_file}")
            
            if not dev_file_exists and not normal_file_exists:
                logger.error("分析文件不存在，请先运行数据分析步骤")
                print("\n❌ 错误: 分析文件不存在，请先运行数据分析步骤\n")
                return None
                
            # 列出分析目录中的所有文件
            logger.info(f"分析目录中的文件列表:")
            for file in os.listdir(analysis_dir):
                logger.info(f"  - {file}")
            
            # 这里应该包含统计数据的生成逻辑
            logger.info("开始导入TagAnalyzer...")
            from src.visualization.tag_analysis import TagAnalyzer
            
            logger.info(f"初始化TagAnalyzer，数据目录: {self.data_dir}")
            tag_analyzer = TagAnalyzer(self.data_dir)
            
            # 生成各类标签的统计数据
            logger.info("获取domain标签统计数据...")
            domain_stats = tag_analyzer._get_tag_counts('domain', top_n=15)
            logger.info(f"domain标签统计: {len(domain_stats)}项")
            
            logger.info("获取user标签统计数据...")
            user_stats = tag_analyzer._get_tag_counts('user', top_n=10)
            logger.info(f"user标签统计: {len(user_stats)}项")
            
            logger.info("获取scenario标签统计数据...")
            scenario_stats = tag_analyzer._get_tag_counts('scenario', top_n=10)
            logger.info(f"scenario标签统计: {len(scenario_stats)}项")
            
            logger.info("获取type标签统计数据...")
            type_stats = tag_analyzer._get_tag_counts('type', top_n=10)
            logger.info(f"type标签统计: {len(type_stats)}项")
            
            logger.info("获取tech_stack标签统计数据...")
            tech_stack_stats = tag_analyzer._get_tag_counts('tech_stack', top_n=15)
            logger.info(f"tech_stack标签统计: {len(tech_stack_stats)}项")
            
            # 保存各类统计数据
            logger.info("保存domain标签统计数据...")
            tag_analyzer._save_stats_to_file(domain_stats, os.path.join(self.stats_dir, "domain_stats.json"), "项目领域分布")
            
            logger.info("保存user标签统计数据...")
            tag_analyzer._save_stats_to_file(user_stats, os.path.join(self.stats_dir, "user_stats.json"), "目标用户分布")
            
            logger.info("保存scenario标签统计数据...")
            tag_analyzer._save_stats_to_file(scenario_stats, os.path.join(self.stats_dir, "scenario_stats.json"), "使用场景分布")
            
            logger.info("保存type标签统计数据...")
            tag_analyzer._save_stats_to_file(type_stats, os.path.join(self.stats_dir, "type_stats.json"), "功能类型分布")
            
            logger.info("保存tech_stack标签统计数据...")
            tag_analyzer._save_stats_to_file(tech_stack_stats, os.path.join(self.stats_dir, "tech_stack_stats.json"), "技术栈分布")
            
            # 将所有统计数据整合到一个模板文件中
            logger.info("整合所有统计数据到模板文件...")
            template_data = {
                "domain": {
                    "title": "项目领域分布",
                    "total": sum(domain_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(domain_stats.values()) * 100, 2)} for k, v in domain_stats.items()]
                },
                "user": {
                    "title": "目标用户分布",
                    "total": sum(user_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(user_stats.values()) * 100, 2)} for k, v in user_stats.items()]
                },
                "scenario": {
                    "title": "使用场景分布",
                    "total": sum(scenario_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(scenario_stats.values()) * 100, 2)} for k, v in scenario_stats.items()]
                },
                "type": {
                    "title": "功能类型分布",
                    "total": sum(type_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(type_stats.values()) * 100, 2)} for k, v in type_stats.items()]
                },
                "tech_stack": {
                    "title": "技术栈分布",
                    "total": sum(tech_stack_stats.values()),
                    "items": [{"name": k, "count": v, "percentage": round(v / sum(tech_stack_stats.values()) * 100, 2)} for k, v in tech_stack_stats.items()]
                }
            }
            
            # 保存到统计数据文件
            logger.info(f"保存标签分析统计数据到文件: {self.tag_stats_data_file}")
            if not self._save_to_file(template_data, self.tag_stats_data_file, "标签分析统计数据"):
                logger.error("保存标签分析统计数据失败")
                print("\n❌ 保存标签分析统计数据失败\n")
                return None
                
            # 同时保存一份作为报告模板
            logger.info(f"保存标签分析报告模板到文件: {self.tag_report_template}")
            if not self._save_to_file(template_data, self.tag_report_template, "标签分析报告模板"):
                logger.warning("保存标签分析报告模板失败，但统计数据已成功生成")
                
            logger.info(f"标签分析统计数据生成成功: {self.tag_stats_data_file}")
            print(f"\n✅ 标签分析统计数据生成成功: {self.tag_stats_data_file}\n")
            return self.tag_stats_data_file
            
        except Exception as e:
            logger.exception(f"生成标签分析统计数据失败: {e}")
            print(f"\n❌ 生成标签分析统计数据失败: {str(e)}\n")
            return None
    
    def generate_trend_analysis_statistics(self, force_recompute=False):
        """
        生成趋势分析的统计数据
        
        Args:
            force_recompute: 是否强制重新计算统计数据
            
        Returns:
            str or None: 成功返回统计数据文件路径，失败返回None
        """
        try:
            # 检查是否已存在统计数据且不需要强制重新计算
            logger.info(f"检查趋势统计数据文件是否存在: {self.trend_stats_data_file}")
            if os.path.exists(self.trend_stats_data_file) and not force_recompute:
                logger.info(f"趋势分析统计数据已存在: {self.trend_stats_data_file}")
                return self.trend_stats_data_file
                
            logger.info("开始生成趋势分析统计数据...")
            
            # 获取分析目录下的CSV文件
            analysis_dir = os.path.join(self.data_dir, "analysis")
            dev_file = os.path.join(analysis_dir, "analyzed_独立开发（程序员）.csv")
            normal_file = os.path.join(analysis_dir, "analyzed_独立开发（一般人员）.csv")
            
            logger.info(f"分析目录: {analysis_dir}")
            logger.info(f"程序员数据文件: {dev_file}, 存在: {os.path.exists(dev_file)}")
            logger.info(f"一般人员数据文件: {normal_file}, 存在: {os.path.exists(normal_file)}")
            
            # 检查分析目录
            if not os.path.exists(analysis_dir):
                logger.error(f"分析目录不存在: {analysis_dir}")
                print(f"\n❌ 错误: 分析目录不存在: {analysis_dir}\n")
                return None
                
            # 检查文件是否存在
            dev_file_exists = os.path.exists(dev_file)
            normal_file_exists = os.path.exists(normal_file)
            
            if not dev_file_exists:
                logger.error(f"程序员分析文件不存在: {dev_file}")
            
            if not normal_file_exists:
                logger.error(f"一般人员分析文件不存在: {normal_file}")
            
            if not dev_file_exists and not normal_file_exists:
                logger.error("分析文件不存在，请先运行数据分析步骤")
                print("\n❌ 错误: 分析文件不存在，请先运行数据分析步骤\n")
                return None
                
            # 列出分析目录中的所有文件
            logger.info(f"分析目录中的文件列表:")
            for file in os.listdir(analysis_dir):
                logger.info(f"  - {file}")
                
            # 这里应该包含趋势统计数据的生成逻辑
            logger.info("开始导入TrendAnalyzer...")
            from src.visualization.trend_analysis import TrendAnalyzer
            
            logger.info(f"初始化TrendAnalyzer，数据目录: {self.data_dir}")
            trend_analyzer = TrendAnalyzer(self.data_dir)
            
            # 获取各种趋势统计数据
            logger.info("分析月度趋势...")
            monthly_trends = trend_analyzer.analyze_monthly_trends(save_path=None, start_year=2020, force_recompute=True)
            
            # 检查是否有其他方法可用，修复 'analyze_domain_yearly_trends' 不存在的问题
            yearly_trends = {}
            try:
                logger.info("分析领域年度趋势...")
                if hasattr(trend_analyzer, 'analyze_domain_yearly_trends'):
                    domain_yearly_trends = trend_analyzer.analyze_domain_yearly_trends(save_path=None, top_domains=5, force_recompute=True)
                    yearly_trends['domain_yearly_trends'] = domain_yearly_trends
                else:
                    logger.warning("TrendAnalyzer没有analyze_domain_yearly_trends方法，跳过该分析")
            except Exception as e:
                logger.warning(f"分析领域年度趋势失败: {e}")
            
            # 同样检查其他方法是否存在
            ai_trends = {}
            try:
                logger.info("分析AI项目趋势...")
                if hasattr(trend_analyzer, 'analyze_ai_projects_trends'):
                    ai_projects_trends = trend_analyzer.analyze_ai_projects_trends(save_path=None, force_recompute=True)
                    ai_trends['ai_projects_trends'] = ai_projects_trends
                else:
                    logger.warning("TrendAnalyzer没有analyze_ai_projects_trends方法，跳过该分析")
            except Exception as e:
                logger.warning(f"分析AI项目趋势失败: {e}")
            
            tech_trends = {}
            try:
                logger.info("分析技术栈趋势...")
                if hasattr(trend_analyzer, 'analyze_tech_stack_trends'):
                    tech_stack_trends = trend_analyzer.analyze_tech_stack_trends(save_path=None, top_techs=8, force_recompute=True)
                    tech_trends['tech_stack_trends'] = tech_stack_trends
                else:
                    logger.warning("TrendAnalyzer没有analyze_tech_stack_trends方法，跳过该分析")
            except Exception as e:
                logger.warning(f"分析技术栈趋势失败: {e}")
            
            # 将所有统计数据整合到一个模板文件中 - 使用实际可用的数据
            logger.info("整合所有趋势统计数据到模板文件...")
            template_data = {
                "monthly_trends": trend_analyzer._load_stats_from_file(trend_analyzer.monthly_trends_file) if hasattr(trend_analyzer, 'monthly_trends_file') else monthly_trends
            }
            
            # 仅添加存在的数据
            if yearly_trends:
                template_data.update(yearly_trends)
            if ai_trends:
                template_data.update(ai_trends)
            if tech_trends:
                template_data.update(tech_trends)
            
            # 保存到统计数据文件
            logger.info(f"保存趋势分析统计数据到文件: {self.trend_stats_data_file}")
            if not self._save_to_file(template_data, self.trend_stats_data_file, "趋势分析统计数据"):
                logger.error("保存趋势分析统计数据失败")
                print("\n❌ 保存趋势分析统计数据失败\n")
                return None
                
            # 同时保存一份作为报告模板
            logger.info(f"保存趋势分析报告模板到文件: {self.trend_report_template}")
            if not self._save_to_file(template_data, self.trend_report_template, "趋势分析报告模板"):
                logger.warning("保存趋势分析报告模板失败，但统计数据已成功生成")
                
            logger.info(f"趋势分析统计数据生成成功: {self.trend_stats_data_file}")
            print(f"\n✅ 趋势分析统计数据生成成功: {self.trend_stats_data_file}\n")
            return self.trend_stats_data_file
            
        except Exception as e:
            logger.exception(f"生成趋势分析统计数据失败: {e}")
            print(f"\n❌ 生成趋势分析统计数据失败: {str(e)}\n")
            return None

    def generate_all_statistics(self, force_recompute=False):
        """
        生成所有统计数据
        
        Args:
            force_recompute: 是否强制重新计算统计数据
            
        Returns:
            dict: 包含生成结果的字典
        """
        results = {
            'tag_stats': None,
            'trend_stats': None
        }
        
        # 生成标签分析统计数据
        tag_stats = self.generate_tag_analysis_statistics(force_recompute=force_recompute)
        if tag_stats:
            results['tag_stats'] = tag_stats
            
        # 生成趋势分析统计数据
        trend_stats = self.generate_trend_analysis_statistics(force_recompute=force_recompute)
        if trend_stats:
            results['trend_stats'] = trend_stats
        
        return results

# 测试代码
if __name__ == "__main__":
    from src.config.settings import BatchManager
    
    # 获取最新批次ID
    batch_id = BatchManager.get_latest_batch_id()
    data_dir = BatchManager.get_batch_dir(batch_id)
    
    generator = StatisticsGenerator(data_dir)
    
    # 生成统计数据
    print("\n=== 生成标签分析统计数据 ===")
    tag_stats = generator.generate_tag_analysis_statistics()
    
    print("\n=== 生成趋势分析统计数据 ===")
    trend_stats = generator.generate_trend_analysis_statistics()
    
    if tag_stats and trend_stats:
        print("\n✅ 所有统计数据生成成功!")
    else:
        print("\n❌ 部分统计数据生成失败，请检查日志") 