import os
import json
import csv
import logging
import time
import requests
import hashlib
from pathlib import Path
from datetime import datetime

from src.config.settings import (
    LLM_API_KEY, LLM_API_URL, LLM_MODEL,
    LLM_MAX_TOKENS, LLM_TEMPERATURE, BatchManager
)

# 配置日志
logger = logging.getLogger(__name__)

class ProjectAnalyzer:
    """项目分析器，使用AI分析项目数据"""

    def __init__(self, batch_id=None):
        """
        初始化项目分析器
        
        Args:
            batch_id: 批次ID，如果为None则使用最新批次
        """
        self.batch_id = batch_id or BatchManager.get_latest_batch_id()
        self.parsed_dir = BatchManager.get_parsed_dir(self.batch_id)
        self.analysis_dir = os.path.join(BatchManager.get_batch_dir(self.batch_id), "analysis")
        os.makedirs(self.analysis_dir, exist_ok=True)
        
        # 缓存目录用于存储已分析过的项目结果
        self.cache_dir = os.path.join(self.analysis_dir, "cache")
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # 提示词模板
        self.prompt_template = self._load_prompt_template()
        
        # SiliconFlow API 默认配置
        self.api_url = LLM_API_URL or "https://api.siliconflow.cn/v1/chat/completions"
        self.model = LLM_MODEL or "Qwen/QwQ-32B"
        
        # 日志记录API配置
        logger.info(f"使用API端点: {self.api_url}")
        logger.info(f"使用模型: {self.model}")
        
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

### 📌 重要提示：
- 保持分析逻辑严谨，优先根据文字表述推断核心功能和用户群体；
- 技术栈可以不写编程语言，仅列关键技术也可；
- 所有标签应尽量从上方提供的集合中选取（不在集合中的可暂时保留，但需显式标注）；
- 总结中避免重复标签内容，需自然表达。
"""
        # 检查是否有自定义提示词模板
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                 "config", "prompt_template.txt")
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
    
    def _call_llm_api(self, prompt):
        """调用SiliconFlow LLM API"""
        if not LLM_API_KEY:
            logger.error("LLM API密钥未设置，请在.env文件中设置LLM_API_KEY")
            return None, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
            
        # 确保使用正确的API URL
        api_url = self.api_url if self.api_url.startswith("http") else "https://api.siliconflow.cn/v1/chat/completions"
        logger.info(f"使用API端点: {api_url}")
            
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {LLM_API_KEY}"
        }
        
        # 使用SiliconFlow API格式构建请求
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": LLM_MAX_TOKENS,
            "temperature": LLM_TEMPERATURE,
            "top_p": 0.7,
            "top_k": 50,
            "frequency_penalty": 0.5,
            "n": 1,
            "response_format": {"type": "text"}
        }
        
        try:
            logger.info(f"正在调用API: {api_url}")
            # 禁用代理
            session = requests.Session()
            session.trust_env = False  # 不使用环境中的代理设置
            
            response = session.post(api_url, headers=headers, json=payload)
            response.raise_for_status()
            
            result = response.json()
            
            # 提取token使用情况
            usage_data = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
            if 'usage' in result:
                usage = result['usage']
                usage_data = {
                    'prompt_tokens': usage.get('prompt_tokens', 0),
                    'completion_tokens': usage.get('completion_tokens', 0),
                    'total_tokens': usage.get('total_tokens', 0)
                }
                logger.info(f"API使用情况 - 输入令牌: {usage_data['prompt_tokens']}, " 
                           f"输出令牌: {usage_data['completion_tokens']}, "
                           f"总令牌: {usage_data['total_tokens']}")
            
            # 解析SiliconFlow API响应
            if ('choices' in result and 
                len(result['choices']) > 0 and 
                'message' in result['choices'][0] and
                'content' in result['choices'][0]['message']):
                
                content = result['choices'][0]['message']['content']
                return self._extract_json_from_response(content), usage_data
            else:
                logger.error(f"API响应格式不符合预期: {result}")
                return None, usage_data
                
        except requests.exceptions.RequestException as e:
            logger.error(f"调用API失败: {e}")
            return None, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
        except json.JSONDecodeError as e:
            logger.error(f"解析API响应JSON失败: {e}")
            return None, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
            
    def _call_llm_api_with_retry(self, prompt, max_retries=3, retry_delay=2):
        """带重试机制的API调用
        
        Args:
            prompt: 提示词
            max_retries: 最大重试次数
            retry_delay: 重试间隔(秒)
            
        Returns:
            (结果, token使用情况)
        """
        for attempt in range(max_retries):
            try:
                result, usage = self._call_llm_api(prompt)
                if result:
                    return result, usage
                    
                # 如果没有结果但没有异常，等待后重试
                logger.warning(f"API调用未返回有效结果，尝试重试 ({attempt+1}/{max_retries})")
                time.sleep(retry_delay)
                
            except Exception as e:
                logger.warning(f"API调用异常，尝试重试 ({attempt+1}/{max_retries}): {e}")
                time.sleep(retry_delay)
        
        # 所有重试都失败
        logger.error(f"API调用在{max_retries}次尝试后仍然失败")
        return None, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}


    def _extract_json_from_response(self, content):
        """从响应中提取JSON内容"""
        try:
            # 尝试直接解析整个响应
            return json.loads(content)
        except json.JSONDecodeError:
            # 如果直接解析失败，尝试从文本中提取JSON部分
            json_pattern = r'```json\s*([\s\S]*?)\s*```'
            import re
            match = re.search(json_pattern, content)
            if match:
                json_str = match.group(1)
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    logger.error(f"从代码块中提取的JSON解析失败")
                    return None
            
            # 尝试匹配花括号包含的内容
            json_pattern = r'\{[\s\S]*\}'
            match = re.search(json_pattern, content)
            if match:
                json_str = match.group(0)
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    logger.error(f"从花括号提取的JSON解析失败")
                    return None
                    
            logger.error(f"无法从响应中提取有效的JSON内容")
            return None
            
    def analyze_project(self, project_name, project_description):
        """分析单个项目"""
        # 生成缓存键
        cache_key = self._get_cache_key(project_name, project_description)
        
        # 检查缓存
        cached_result = self._get_cached_analysis(cache_key)
        if cached_result:
            logger.info(f"使用缓存的分析结果: {project_name}")
            # 缓存结果没有token使用情况，返回零值
            return cached_result, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0, 'cached': True}
            
        # 准备提示词
        prompt = self.prompt_template.replace(
            "{{项目描述}}", 
            f"项目名称：{project_name}\n\n{project_description}"
        )
        
        # 调用API（使用重试机制）
        analysis_result, token_usage = self._call_llm_api_with_retry(prompt)
        
        if analysis_result:
            # 保存到缓存
            self._save_analysis_to_cache(cache_key, analysis_result)
            logger.info(f"成功分析项目: {project_name}")
            return analysis_result, token_usage
        else:
            logger.error(f"项目分析失败: {project_name}")
            return None, token_usage
            
    def process_csv(self, input_csv, output_csv):
        """处理CSV文件，分析其中的项目"""
        try:
            # 读取原始CSV数据
            with open(input_csv, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                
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
                    
                    tags = analysis.get('tags', {})
                    row['domain'] = tags.get('domain', '')
                    row['scenario'] = tags.get('scenario', '')
                    row['type'] = tags.get('type', '')
                    row['tech_stack'] = ', '.join(tags.get('tech_stack', []))
                    row['user'] = tags.get('user', '')
                    
                    successful += 1
                    
                # 休眠一小段时间，避免API请求过快
                time.sleep(0.5)
                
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
            return True
            
        except Exception as e:
            logger.exception(f"处理CSV时出错: {e}")
            return False

    def analyze_all_projects(self):
        """分析批次中的所有项目"""
        try:
            csv_files = []
            # 查找所有CSV文件
            for file in os.listdir(self.parsed_dir):
                if file.endswith('.csv'):
                    csv_files.append(file)
                    
            if not csv_files:
                logger.error(f"在{self.parsed_dir}中未找到CSV文件")
                return False
                
            success = True
            for csv_file in csv_files:
                input_path = os.path.join(self.parsed_dir, csv_file)
                output_filename = f"analyzed_{csv_file}"
                output_path = os.path.join(self.analysis_dir, output_filename)
                
                logger.info(f"开始处理文件: {csv_file}")
                if self.process_csv(input_path, output_path):
                    logger.info(f"成功处理文件: {csv_file}")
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