import os
import json
import csv
import logging
import time
import requests
import hashlib
from pathlib import Path
from datetime import datetime

from src.config.settings import BatchManager
from src.utils.llm_client import LLMClient

# 配置日志
logger = logging.getLogger(__name__)

class ProjectAnalyzer:
    """项目分析器，使用AI分析项目数据"""

    # 定义调用时间间隔
    CALL_INTERVAL = 0.1  # 秒
    RETRY_INTERVAL = 0.5  # 秒


    def __init__(self, batch_id=None):
        """
        Initialize the project analyzer
        
        Args:
            batch_id: Batch ID, if None use the latest batch
        """
        self.batch_id = batch_id or BatchManager.get_latest_batch_id()
        self.parsed_dir = BatchManager.get_parsed_dir(self.batch_id)
        self.analysis_dir = os.path.join(BatchManager.get_batch_dir(self.batch_id), "analysis")
        os.makedirs(self.analysis_dir, exist_ok=True)
        
        # Cache directory for storing analyzed project results
        self.cache_dir = os.path.join(self.analysis_dir, "cache")
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # Prompt template
        self.prompt_template = self._load_prompt_template()
        
        # Initialize LLM client
        self.llm_client = LLMClient()
    
    def _load_prompt_template(self):
        """加载提示词模板"""
        default_prompt = """
你是一个项目分析专家，请你从如下项目描述中，识别其背后的动机与目标，并进行如下维度分析：

项目描述：
{{项目描述}}

请以 JSON 格式返回如下内容：

{
  "summary": "一句话总结该项目解决了什么问题，服务了什么用户，使用了什么关键技术。",
  "tags": {
    "domain": "从固定集合中选择，如：AI工具, 内容创作, 视频音频, 教育学习, 图片处理, 社交娱乐, SEO营销, 导航聚合, 编程开发, 生活服务, 游戏工具 等",
    "scenario": "项目使用场景，如：图像翻译, 批量图像生成, 内容本地化, 数据备份, 阅读辅助, 视频下载, 简历制作, 营销宣传, 隐私保护, 时间管理 等",
    "type": "功能类型，如：自动化生成, 数据提取, 多人互动, 内容聚合, 文件整理, 转换压缩, AI增强, 编辑器工具, 导航聚合, 视觉辅助 等",
    "tech_stack": ["列出核心技术关键词，例如：Python", "JavaScript", "OCR", "GPT-4", "Tauri", "Vue", "OpenCV", "Stable Diffusion"],
    "user": "目标用户，如：普通用户, 开发者, 学生, 电商商家, 内容创作者, 团队协作用户, 设计师, 营销人员 等"
  }
}

"""
        # 检查是否有自定义提示词模板
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                 "config", "templates", "analysis.txt")
        if os.path.exists(prompt_path):
            try:
                with open(prompt_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                logger.error(f"读取提示词模板失败: {e}")
                
        return default_prompt
        
    def _get_cache_key(self, project_name, project_desc):
        """生成缓存键"""
        content = f"{project_name}:{project_desc}"
        return hashlib.md5(content.encode('utf-8')).hexdigest()
        
    def _get_cached_analysis(self, cache_key):
        """获取缓存的分析结果"""
        cache_path = os.path.join(self.cache_dir, f"{cache_key}.json")
        if os.path.exists(cache_path):
            try:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"读取缓存分析结果失败: {e}")
        return None
        
    def _save_analysis_to_cache(self, cache_key, analysis_result):
        """保存分析结果到缓存"""
        cache_path = os.path.join(self.cache_dir, f"{cache_key}.json")
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(analysis_result, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存分析结果到缓存失败: {e}")
    


    def _validate_analysis_format(self, analysis):
        """验证分析结果是否符合预期格式
        
        Args:
            analysis: 解析后的JSON对象
            
        Returns:
            bool: 格式是否正确
        """
        if not isinstance(analysis, dict):
            logger.error("分析结果不是一个字典对象")
            return False
            
        # 验证summary字段
        if "summary" not in analysis:
            logger.error("分析结果中缺少summary字段")
            return False
            
        # 验证tags字段
        if "tags" not in analysis:
            logger.error("分析结果中缺少tags字段")
            return False
            
        tags = analysis["tags"]
        if not isinstance(tags, dict):
            logger.error("tags不是字典类型")
            return False
            
        # 验证tags中的必要字段
        required_tag_fields = ["domain", "scenario", "type", "tech_stack", "user"]
        for field in required_tag_fields:
            if field not in tags:
                logger.error(f"tags中缺少{field}字段")
                return False
                
            # 标签值必须是字符串或列表类型
            value = tags[field]
            if not (isinstance(value, str) or isinstance(value, list)):
                logger.warning(f"{field}既不是字符串也不是列表，而是{type(value)}，需要修复")
                # 虽然不是理想格式，但我们允许后续处理修复
                
        return True


    def _extract_json_from_response(self, content):
        """从响应中提取JSON内容并验证格式
        
        Returns:
            tuple: (json_object, is_valid_format)
        """
        logger.debug(f"提取JSON，内容长度: {len(content)}")
        logger.debug(f"内容前200字符: {content[:200]}")
        
        try:
            # 尝试直接解析整个响应
            result = json.loads(content)
            logger.debug(f"成功直接解析JSON: {type(result)}")
            is_valid = self._validate_analysis_format(result)
            return result, is_valid
        except json.JSONDecodeError:
            # 如果直接解析失败，尝试从文本中提取JSON部分
            logger.debug("直接解析失败，尝试提取JSON部分")
            json_pattern = r'```json\s*([\s\S]*?)\s*```'
            import re
            match = re.search(json_pattern, content)
            if match:
                json_str = match.group(1)
                try:
                    result = json.loads(json_str)
                    logger.debug(f"成功从代码块解析JSON: {type(result)}")
                    is_valid = self._validate_analysis_format(result)
                    return result, is_valid
                except json.JSONDecodeError:
                    logger.error(f"从代码块中提取的JSON解析失败")
            
            # 尝试匹配花括号包含的内容
            json_pattern = r'\{[\s\S]*\}'
            match = re.search(json_pattern, content)
            if match:
                json_str = match.group(0)
                try:
                    result = json.loads(json_str)
                    logger.debug(f"成功从花括号解析JSON: {type(result)}")
                    is_valid = self._validate_analysis_format(result)
                    return result, is_valid
                except json.JSONDecodeError:
                    logger.error(f"从花括号提取的JSON解析失败")
                    
            logger.error(f"无法从响应中提取有效的JSON内容")
            # 提供默认的有效JSON结构
            default_result = {
                "summary": "解析失败",
                "tags": {
                    "domain": "未知",
                    "scenario": "未知",
                    "type": "未知",
                    "tech_stack": [],
                    "user": "未知"
                }
            }
            return default_result, False
            
    def analyze_project(self, project_name, project_description):
        """Analyze a single project"""
        # Generate cache key
        cache_key = self._get_cache_key(project_name, project_description)
        
        # Check cache
        cached_result = self._get_cached_analysis(cache_key)
        if cached_result:
            logger.info(f"Using cached analysis result: {project_name}")
            # Validate cache result format
            if not self._validate_analysis_format(cached_result):
                logger.warning(f"Cached analysis format is incorrect, re-analyzing: {project_name}")
            else:
                # Cache result is correct, return zero token consumption
                return cached_result, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0, 'cached': True}
                
        # Prepare prompt
        prompt = self.prompt_template.replace(
            "{{项目描述}}", 
            f"项目名称：{project_name}\n\n{project_description}"
        )
        
        # Default result if all fails
        default_result = {
            "summary": "多次尝试后无法获得有效分析",
            "tags": {
                "domain": "未知",
                "scenario": "未知",
                "type": "未知",
                "tech_stack": [],
                "user": "未知"
            }
        }
        
        # Call API (with retry mechanism)
        analysis_result, token_usage = self.llm_client.call_with_retry(
            prompt=prompt,
            max_retries=2,
            extract_json=True,
            validate_func=self._validate_analysis_format,
            default_result=default_result
        )
        
        # Record retry info in token_usage
        token_usage['retries'] = True if token_usage['total_tokens'] > 0 else False
        
        if analysis_result:
            # Save to cache
            self._save_analysis_to_cache(cache_key, analysis_result)
            logger.info(f"Successfully analyzed project: {project_name}")
            return analysis_result, token_usage
        else:
            logger.error(f"Project analysis failed: {project_name}")
            return None, token_usage
            
    def process_csv(self, input_csv, output_csv, debug_mode=False, debug_limit=30):
        """处理CSV文件，分析其中的项目"""
        try:
            # 读取原始CSV数据
            with open(input_csv, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                
            # 在调试模式下限制处理行数
            if debug_mode and len(rows) > debug_limit:
                rows = rows[:debug_limit]
                logger.info(f"调试模式: 仅处理前{debug_limit}个项目")
                
            # 分析结果字段
            analysis_fields = [
                'summary', 'domain', 'scenario', 'type', 
                'tech_stack', 'user'
            ]
                
            # 总行数
            total_rows = len(rows)
            logger.info(f"开始处理CSV，共{total_rows}行数据")
            
            # 初始化token使用统计
            token_usage_data = []
            total_tokens = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
            
            # 处理每一行
            successful = 0
            for i, row in enumerate(rows):
                logger.info(f"处理第{i+1}/{total_rows}行: {row.get('项目名称', '')}")
                
                # 提取项目信息
                project_name = row.get('项目名称', '')
                project_desc = row.get('项目简介', '')
                
                if not project_name or not project_desc:
                    logger.warning(f"跳过不完整的项目信息: {project_name}")
                    continue
                
                # 分析项目
                analysis, token_usage = self.analyze_project(project_name, project_desc)
                
                # 记录token使用情况
                token_usage_record = {
                    'project_name': project_name,
                    'prompt_tokens': token_usage['prompt_tokens'],
                    'completion_tokens': token_usage['completion_tokens'],
                    'total_tokens': token_usage['total_tokens'],
                    'cached': token_usage.get('cached', False)
                }
                token_usage_data.append(token_usage_record)
                
                # 累加总token使用量（只累加非缓存的请求）
                if not token_usage.get('cached', False):
                    total_tokens['prompt_tokens'] += token_usage['prompt_tokens']
                    total_tokens['completion_tokens'] += token_usage['completion_tokens']
                    total_tokens['total_tokens'] += token_usage['total_tokens']
                
                if analysis:
                    # 将分析结果添加到行数据中
                    row['summary'] = analysis.get('summary', '')
                    
                    # 处理tags，确保其为dict类型
                    tags = analysis.get('tags', {})
                    if not isinstance(tags, dict):
                        logger.warning(f"项目 {project_name} 的tags不是字典类型，而是 {type(tags)}，尝试修复")
                        # 记录实际结构，帮助调试
                        logger.debug(f"Tags内容: {tags}")
                        # 创建空字典作为替代
                        tags = {}
                    
                    # 辅助函数：格式化标签值（支持字符串和列表）
                    def format_tag(value):
                        if isinstance(value, list):
                            return ' | '.join(str(item) for item in value if item)
                        elif isinstance(value, str):
                            return value
                        else:
                            return str(value) if value is not None else ''
                    
                    # 处理各种标签类型（均支持字符串或列表）
                    row['domain'] = format_tag(tags.get('domain', ''))
                    row['scenario'] = format_tag(tags.get('scenario', ''))
                    row['type'] = format_tag(tags.get('type', ''))
                    row['tech_stack'] = format_tag(tags.get('tech_stack', []))
                    row['user'] = format_tag(tags.get('user', ''))
                    
                    successful += 1
                    
                # 休眠一小段时间，避免API请求过快
                time.sleep(self.CALL_INTERVAL)
                
            # 保存结果
            fieldnames = list(rows[0].keys()) if rows else []
            
            with open(output_csv, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
                
            # 保存token使用报告
            csv_basename = os.path.basename(input_csv)
            token_report_path = os.path.join(self.analysis_dir, f"token_usage_{csv_basename}")
            self._save_token_usage_report(token_usage_data, total_tokens, token_report_path)
                
            logger.info(f"CSV处理完成，成功分析{successful}/{total_rows}个项目")
            return True, successful
            
        except Exception as e:
            logger.exception(f"处理CSV时出错: {e}")
            return False, 0
        
    def analyze_all_projects(self, debug_mode=False, debug_limit=50):
        """
        分析批次中的所有项目
        
        Args:
            debug_mode: 是否启用调试模式
            debug_limit: 调试模式下总共处理的最大项目数
                
        Returns:
            bool: 成功返回True，失败返回False
        """
        try:
            if debug_mode:
                logger.info(f"调试模式启用: 批次总共将处理最多{debug_limit}个项目")
                    
            csv_files = []
            # 查找所有CSV文件
            for file in os.listdir(self.parsed_dir):
                if file.endswith('.csv'):
                    csv_files.append(file)
                    
            if not csv_files:
                logger.error(f"在{self.parsed_dir}中未找到CSV文件")
                return False
                    
            # 在调试模式下跟踪已处理的项目数量
            processed_count = 0
            total_limit_reached = False
                    
            success = True
            for csv_file in csv_files:
                if debug_mode and total_limit_reached:
                    logger.info(f"已达到调试模式总项目数限制，跳过后续文件: {csv_file}")
                    continue
                    
                input_path = os.path.join(self.parsed_dir, csv_file)
                output_filename = f"analyzed_{csv_file}"
                output_path = os.path.join(self.analysis_dir, output_filename)
                
                logger.info(f"开始处理文件: {csv_file}")
                
                # 计算此文件应处理的项目数
                this_file_limit = debug_limit - processed_count if debug_mode else None
                
                # 如果调试模式下已无项目可处理，则跳过
                if debug_mode and this_file_limit <= 0:
                    logger.info(f"已达到调试模式总项目数限制，跳过文件: {csv_file}")
                    continue
                    
                result, items_processed = self.process_csv(
                    input_path, 
                    output_path, 
                    debug_mode=debug_mode, 
                    debug_limit=this_file_limit
                )
                
                if result:
                    logger.info(f"成功处理文件: {csv_file}")
                    if debug_mode:
                        processed_count += items_processed
                        logger.info(f"调试模式: 已处理 {processed_count}/{debug_limit} 个项目")
                        if processed_count >= debug_limit:
                            logger.info("已达到调试模式项目处理上限")
                            total_limit_reached = True
                else:
                    logger.error(f"处理文件失败: {csv_file}")
                    success = False
                    
            return success
                
        except Exception as e:
            logger.exception(f"分析所有项目时出错: {e}")
            return False
        
    def _save_token_usage_report(self, token_usage_data, total_tokens, output_path):
        """
        保存token使用报告
        
        Args:
            token_usage_data: 每个项目的token使用记录列表
            total_tokens: 累计token使用情况
            output_path: 输出文件路径
        """
        try:
            # 写入详细的token使用情况
            with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
                fieldnames = ['project_name', 'prompt_tokens', 'completion_tokens', 'total_tokens', 'cached']
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(token_usage_data)
                
                # 添加空行
                writer.writerow({field: '' for field in fieldnames})
                
                # 添加总计
                writer.writerow({
                    'project_name': '总计',
                    'prompt_tokens': total_tokens['prompt_tokens'],
                    'completion_tokens': total_tokens['completion_tokens'],
                    'total_tokens': total_tokens['total_tokens'],
                    'cached': ''
                })
            
            # 创建一个摘要文件，方便查看
            summary_path = os.path.join(self.analysis_dir, "token_usage_summary.txt")
            with open(summary_path, 'a', encoding='utf-8') as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                csv_name = os.path.basename(output_path)
                f.write(f"[{timestamp}] {csv_name}:\n")
                f.write(f"  项目数量: {len(token_usage_data)}\n")
                f.write(f"  缓存使用: {sum(1 for item in token_usage_data if item['cached'])}\n")
                f.write(f"  API 请求: {sum(1 for item in token_usage_data if not item['cached'])}\n")
                f.write(f"  总输入tokens: {total_tokens['prompt_tokens']}\n")
                f.write(f"  总输出tokens: {total_tokens['completion_tokens']}\n")
                f.write(f"  总消耗tokens: {total_tokens['total_tokens']}\n\n")
            
            logger.info(f"Token使用报告已保存至 {output_path}")
            logger.info(f"Token使用摘要已追加至 {summary_path}")
            
            # 更新批次元数据中的token使用情况
            try:
                metadata = BatchManager.get_batch_metadata(self.batch_id)
                if 'token_usage' not in metadata:
                    metadata['token_usage'] = {}
                
                metadata['token_usage'].update({
                    'total_prompt_tokens': total_tokens['prompt_tokens'],
                    'total_completion_tokens': total_tokens['completion_tokens'],
                    'total_tokens': total_tokens['total_tokens'],
                    'analysis_timestamp': datetime.now().isoformat()
                })
                
                batch_dir = BatchManager.get_batch_dir(self.batch_id)
                with open(os.path.join(batch_dir, "metadata.json"), "w", encoding="utf-8") as f:
                    json.dump(metadata, f, sort_keys=True, indent=2, ensure_ascii=False)
                    
            except Exception as e:
                logger.error(f"更新批次元数据中的token使用情况失败: {e}")
                
        except Exception as e:
            logger.error(f"保存token使用报告失败: {e}")