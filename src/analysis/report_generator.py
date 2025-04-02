import os
import json
import logging
import requests
from pathlib import Path
import time

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ReportGenerator:
    """报告生成器，负责生成统计数据和调用LLM生成文本报告"""
    
    def __init__(self, data_dir=None, api_key=None, api_url=None, model=None, disable_proxy=False):
        """
        初始化报告生成器
        
        Args:
            data_dir: 数据目录，默认为None（使用最新数据）
            api_key: LLM API密钥，默认为None（从环境变量中获取）
            api_url: LLM API地址，默认为None（使用默认地址）
            model: 使用的模型名称，默认为None（使用默认模型）
            disable_proxy: 是否禁用代理，默认为False
        """
        from src.config.settings import (
            LLM_API_KEY, LLM_API_URL, LLM_MODEL, BatchManager
        )
        
        # 设置数据目录
        self.data_dir = data_dir or BatchManager.get_batch_dir()
        self.stats_dir = os.path.join(self.data_dir, "stats")
        self.reports_dir = os.path.join(self.data_dir, "reports")
        
        logger.info(f"初始化报告生成器: data_dir={self.data_dir}")
        logger.info(f"统计数据目录: {self.stats_dir}")
        logger.info(f"报告目录: {self.reports_dir}")
        
        # 创建目录
        os.makedirs(self.stats_dir, exist_ok=True)
        os.makedirs(self.reports_dir, exist_ok=True)
        
        # API配置
        self.api_key = api_key or LLM_API_KEY
        self.api_url = api_url or LLM_API_URL or "https://api.siliconflow.cn/v1/chat/completions"
        self.model = model or LLM_MODEL
        self.disable_proxy = disable_proxy
        
        # 检查API密钥
        if not self.api_key:
            logger.warning("未提供LLM API密钥，将无法生成LLM分析报告")
        
        # 统计数据和报告模板文件路径
        self.tag_stats_data_file = os.path.join(self.stats_dir, "tag_analysis_stats.json")
        self.trend_stats_data_file = os.path.join(self.stats_dir, "trend_analysis_stats.json")
        self.tag_report_template = os.path.join(self.stats_dir, "tag_analysis_report_template.json")
        self.trend_report_template = os.path.join(self.stats_dir, "trend_analysis_report_template.json")
        
        logger.info(f"标签统计数据文件: {self.tag_stats_data_file}")
        logger.info(f"趋势统计数据文件: {self.trend_stats_data_file}")
            
    def _call_llm_api(self, prompt, max_retries=2):
        """调用LLM API生成文本"""
        if not self.api_key:
            logger.error("未提供LLM API密钥，无法调用API")
            return None
            
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": 3000,
            "temperature": 0.7,
            "top_p": 0.7,
            "top_k": 50,
            "frequency_penalty": 0.5,
            "n": 1,
            "response_format": {"type": "text"}
        }
        
        # 处理代理设置
        proxies = None
        if self.disable_proxy:
            proxies = {'http': None, 'https': None}
        
        # 重试机制
        for attempt in range(max_retries + 1):
            try:
                logger.info(f"正在调用API: {self.api_url}，尝试次数: {attempt + 1}")
                
                response = requests.post(
                    self.api_url,
                    headers=headers,
                    json=payload,
                    timeout=60,
                    proxies=proxies
                )
                response.raise_for_status()
                
                result = response.json()
                
                # 提取API响应内容
                if ('choices' in result and 
                    len(result['choices']) > 0 and 
                    'message' in result['choices'][0] and
                    'content' in result['choices'][0]['message']):
                    
                    content = result['choices'][0]['message']['content']
                    return content
                else:
                    logger.error(f"API响应格式不符合预期: {result}")
                    
            except Exception as e:
                logger.error(f"API调用失败: {str(e)}")
                if attempt < max_retries:
                    wait_time = 1 * (2 ** attempt)  # 指数退避策略
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                    
        logger.error(f"已达到最大重试次数 {max_retries}，API调用失败")
        return None
        
    def _generate_tag_analysis_prompt(self, template_data):
        """生成标签分析的提示词"""
        prompt = """
你是一位专业的数据分析师，需要基于以下中国独立开发者项目的标签分析数据，生成一篇专业的分析报告。
报告应该分析各类标签的分布情况，揭示独立开发者项目的领域分布、目标用户、使用场景、功能类型以及技术栈偏好等特点。

请确保报告内容专业、客观，并提供有价值的洞察。报告应包含以下部分：
1. 简介：概述分析目的和数据来源
2. 领域分布分析：分析项目在各个领域的分布情况，重点关注主流领域
3. 目标用户分析：分析项目针对的用户群体分布
4. 使用场景分析：分析项目的主要应用场景
5. 功能类型分析：分析项目的功能类型分布
6. 技术栈分析：分析项目采用的主要技术栈
7. 综合洞察与启示：综合以上分析，给出对独立开发者社区的洞察和启示

分析数据：
"""
        
        # 添加数据
        prompt += json.dumps(template_data, ensure_ascii=False, indent=2)
        
        # 添加额外指导
        prompt += """

请基于以上数据生成一篇专业、全面的分析报告。确保报告格式清晰，内容有深度，并提供有价值的洞察。
报告应使用Markdown格式，正文中可以适当添加表格或简单视觉元素的文本描述来增强表达。
最终报告应该能够帮助读者了解中国独立开发者的项目特点和趋势，为潜在独立开发者提供参考和启发。

请直接返回报告的Markdown文本，无需添加额外说明。
"""
        
        return prompt
        
    def _generate_trend_analysis_prompt(self, template_data):
        """生成趋势分析的提示词"""
        prompt = """
你是一位专业的数据分析师，需要基于以下中国独立开发者项目的时间趋势分析数据，生成一篇专业的趋势报告。
报告应该分析项目数量随时间的变化趋势，各领域、技术栈的发展变化，以及AI相关项目的增长状况。

请确保报告内容专业、客观，并提供有价值的时间维度洞察。报告应包含以下部分：
1. 简介：概述分析目的和数据来源
2. 项目数量趋势分析：分析月度项目数量变化趋势，识别增长模式和季节性特点
3. 领域分布趋势：分析各领域项目数量随时间的变化，识别新兴领域和衰退领域
4. AI项目趋势分析：分析AI相关项目的增长趋势及其在总体中的占比变化
5. 技术栈演变：分析主要技术栈的采用率随时间的变化情况
6. 趋势预测与洞察：基于历史数据，对未来趋势进行合理推测，提供战略性洞察

分析数据：
"""
        
        # 添加数据
        prompt += json.dumps(template_data, ensure_ascii=False, indent=2)
        
        # 添加额外指导
        prompt += """

请基于以上数据生成一篇专业、全面的时间趋势分析报告。确保报告格式清晰，内容有深度，并提供有价值的洞察。
报告应使用Markdown格式，正文中可以适当添加表格或简单视觉元素的文本描述来增强表达。
最终报告应该能够帮助读者了解中国独立开发者项目的发展趋势、技术演变路径，以及未来可能的发展方向。

请直接返回报告的Markdown文本，无需添加额外说明。
"""
        
        return prompt
    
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
    
    # 第一步：生成统计数据
    def generate_tag_analysis_statistics(self, force_recompute=False):
        """
        步骤1: 生成标签分析的统计数据
        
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
        步骤1: 生成趋势分析的统计数据
        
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
    
    # 第二步：生成文字报告
    def generate_tag_analysis_report(self, output_file=None, force_recompute_stats=False):
        """
        步骤2: 生成标签分析报告
        
        Args:
            output_file: 输出文件路径，默认为None（使用默认路径）
            force_recompute_stats: 是否强制重新计算统计数据
            
        Returns:
            str or None: 成功返回报告文件路径，失败返回None
        """
        # 步骤1: 确保统计数据已生成
        stats_file = self.generate_tag_analysis_statistics(force_recompute=force_recompute_stats)
        if not stats_file:
            logger.error("未能生成标签分析统计数据，无法继续生成报告")
            return None
            
        try:
            # 检查模板文件是否存在
            if not os.path.exists(self.tag_report_template):
                logger.error(f"标签分析报告模板文件不存在: {self.tag_report_template}")
                return None
                
            # 读取模板数据
            with open(self.tag_report_template, 'r', encoding='utf-8') as f:
                template_data = json.load(f)
                
            # 步骤2: 生成LLM报告
            # 生成提示词
            prompt = self._generate_tag_analysis_prompt(template_data)
            
            # 调用LLM API
            logger.info("正在生成标签分析报告文本...")
            report_text = self._call_llm_api(prompt)
            
            if not report_text:
                logger.error("生成报告文本失败")
                print("\n❌ 生成标签分析报告文本失败\n")
                return None
                
            # 保存报告
            if output_file is None:
                output_file = os.path.join(self.reports_dir, "tag_analysis_report.md")
                
            if not self._save_to_file(report_text, output_file, "标签分析报告"):
                logger.error("保存标签分析报告失败")
                print("\n❌ 保存标签分析报告失败\n")
                return None
                
            logger.info(f"标签分析报告生成成功: {output_file}")
            print(f"\n✅ 标签分析报告生成成功: {output_file}\n")
            return output_file
            
        except Exception as e:
            logger.exception(f"生成标签分析报告失败: {e}")
            print(f"\n❌ 生成标签分析报告失败: {str(e)}\n")
            return None
    
    def generate_trend_analysis_report(self, output_file=None, force_recompute_stats=False):
        """
        步骤2: 生成趋势分析报告
        
        Args:
            output_file: 输出文件路径，默认为None（使用默认路径）
            force_recompute_stats: 是否强制重新计算统计数据
            
        Returns:
            str or None: 成功返回报告文件路径，失败返回None
        """
        # 步骤1: 确保统计数据已生成
        stats_file = self.generate_trend_analysis_statistics(force_recompute=force_recompute_stats)
        if not stats_file:
            logger.error("未能生成趋势分析统计数据，无法继续生成报告")
            return None
            
        try:
            # 检查模板文件是否存在
            if not os.path.exists(self.trend_report_template):
                logger.error(f"趋势分析报告模板文件不存在: {self.trend_report_template}")
                return None
                
            # 读取模板数据
            with open(self.trend_report_template, 'r', encoding='utf-8') as f:
                template_data = json.load(f)
                
            # 步骤2: 生成LLM报告
            # 生成提示词
            prompt = self._generate_trend_analysis_prompt(template_data)
            
            # 调用LLM API
            logger.info("正在生成趋势分析报告文本...")
            report_text = self._call_llm_api(prompt)
            
            if not report_text:
                logger.error("生成报告文本失败")
                print("\n❌ 生成趋势分析报告文本失败\n")
                return None
                
            # 保存报告
            if output_file is None:
                output_file = os.path.join(self.reports_dir, "trend_analysis_report.md")
                
            if not self._save_to_file(report_text, output_file, "趋势分析报告"):
                logger.error("保存趋势分析报告失败")
                print("\n❌ 保存趋势分析报告失败\n")
                return None
                
            logger.info(f"趋势分析报告生成成功: {output_file}")
            print(f"\n✅ 趋势分析报告生成成功: {output_file}\n")
            return output_file
            
        except Exception as e:
            logger.exception(f"生成趋势分析报告失败: {e}")
            print(f"\n❌ 生成趋势分析报告失败: {str(e)}\n")
            return None
    
    def generate_comprehensive_report(self, output_file=None, force_recompute_stats=False, skip_stats_generation=False):
        """
        生成综合分析报告（包含标签分析和趋势分析）
        
        Args:
            output_file: 输出文件路径，默认为None（使用默认路径）
            force_recompute_stats: 是否强制重新计算统计数据
            skip_stats_generation: 是否跳过统计数据生成，直接使用已有统计数据生成报告
            
        Returns:
            dict or None: 成功返回包含报告信息的字典，失败返回None
        """
        # 检查是否需要生成统计数据
        if not skip_stats_generation:
            # 分别生成两个报告的统计数据
            tag_stats_file = self.generate_tag_analysis_statistics(force_recompute=force_recompute_stats)
            trend_stats_file = self.generate_trend_analysis_statistics(force_recompute=force_recompute_stats)
            
            if not tag_stats_file or not trend_stats_file:
                logger.error("生成部分统计数据失败，无法继续生成报告")
                return None
        else:
            # 检查统计数据是否已存在
            if not os.path.exists(self.tag_stats_data_file) or not os.path.exists(self.trend_report_template):
                logger.error("未找到必要的统计数据文件，请先生成统计数据")
                return None
        
        # 分别生成两个报告
        tag_report_path = self.generate_tag_analysis_report(force_recompute_stats=False)
        trend_report_path = self.generate_trend_analysis_report(force_recompute_stats=False)
        
        if not tag_report_path or not trend_report_path:
            logger.error("生成部分报告失败，无法继续生成综合报告")
            return None
        
        try:
            # 读取两个报告内容
            with open(tag_report_path, 'r', encoding='utf-8') as f:
                tag_report = f.read()
                
            with open(trend_report_path, 'r', encoding='utf-8') as f:
                trend_report = f.read()
                
            # 合并报告
            comprehensive_report = f"""# 中国独立开发者项目综合分析报告

## 目录
1. [项目标签分析](#项目标签分析)
2. [项目时间趋势分析](#项目时间趋势分析)
3. [综合洞察与结论](#综合洞察与结论)

<a id="项目标签分析"></a>
# 项目标签分析

{tag_report}

<a id="项目时间趋势分析"></a>
# 项目时间趋势分析

{trend_report}

<a id="综合洞察与结论"></a>
# 综合洞察与结论

"""
            
            # 生成综合洞察部分的提示词
            insights_prompt = f"""
你是一位专业的数据分析师，现在需要对中国独立开发者项目的标签分析和时间趋势分析进行综合，
生成一段"综合洞察与结论"部分，用于完善一份完整的分析报告。

以下是已有的标签分析报告：
{tag_report}

以下是已有的时间趋势分析报告：
{trend_report}

请基于上述两份报告内容，编写一个"综合洞察与结论"部分，需要：
1. 将标签分析和时间趋势分析的重要发现进行整合
2. 提供对中国独立开发者生态的整体深入洞察
3. 给出对潜在独立开发者的有价值建议和启示
4. 对于投资者和技术关注者提供参考观点

请直接返回这个"综合洞察与结论"部分的Markdown文本，无需添加标题或额外说明。
确保内容深入、专业且有实际价值。
"""
            
            # 调用LLM API生成综合洞察部分
            logger.info("正在生成综合洞察部分...")
            insights_text = self._call_llm_api(insights_prompt)
            
            if insights_text:
                comprehensive_report += insights_text
            else:
                logger.warning("生成综合洞察部分失败，将使用占位文本")
                comprehensive_report += "由于技术原因，未能生成综合洞察部分。请参考上述两部分报告内容进行综合分析。"
                
            # 保存报告
            if output_file is None:
                output_file = os.path.join(self.reports_dir, "comprehensive_analysis_report.md")
                
            if not self._save_to_file(comprehensive_report, output_file, "综合分析报告"):
                logger.error("保存综合分析报告失败")
                print("\n❌ 保存综合分析报告失败\n")
                return None
                
            logger.info(f"综合分析报告生成成功: {output_file}")
            print(f"\n✅ 综合分析报告生成成功: {output_file}\n")
            
            # 返回包含所有报告信息的字典
            return {
                "batch_id": os.path.basename(str(self.data_dir)),
                "reports": [
                    ("标签分析报告", tag_report_path),
                    ("趋势分析报告", trend_report_path),
                    ("综合分析报告", output_file)
                ]
            }
            
        except Exception as e:
            logger.exception(f"生成综合分析报告失败: {e}")
            print(f"\n❌ 生成综合分析报告失败: {str(e)}\n")
            return None

# 测试代码
if __name__ == "__main__":
    from src.config.settings import BatchManager
    
    # 获取最新批次ID
    batch_id = BatchManager.get_latest_batch_id()
    data_dir = BatchManager.get_batch_dir(batch_id)
    
    generator = ReportGenerator(data_dir)
    
    # 生成统计数据
    print("\n=== 生成标签分析统计数据 ===")
    tag_stats = generator.generate_tag_analysis_statistics()
    
    print("\n=== 生成趋势分析统计数据 ===")
    trend_stats = generator.generate_trend_analysis_statistics()
    
    # 生成报告
    if tag_stats and trend_stats:
        print("\n=== 生成综合分析报告 ===")
        result = generator.generate_comprehensive_report()
        
        if result:
            print(f"\n全部报告生成成功:")
            for report_name, report_path in result['reports']:
                print(f"- {report_name}: {report_path}")
        else:
            print("\n报告生成失败，请检查日志")
    else:
        print("\n统计数据生成失败，无法继续生成报告") 