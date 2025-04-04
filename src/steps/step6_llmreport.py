#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
步骤6: 使用LLM生成数据分析报告
基于统计数据生成分析报告
"""

import os
import json
import logging
import time
from pathlib import Path

from src.config.settings import BatchManager
from src.utils.llm_client import LLMClient

# 配置日志
logger = logging.getLogger(__name__)

def generate_llm_reports(batch_id=None, report_type="all", disable_proxy=True):
    """
    生成LLM分析报告
    
    Args:
        batch_id: 批次ID，默认为None（使用最新批次）
        report_type: 报告类型，可选 "tag", "trend", "all"，默认为 "all"
        disable_proxy: 是否禁用系统代理
    
    Returns:
        dict or None: 成功返回包含报告信息的字典，失败返回None
    """
    try:
        # 获取批次目录
        batch_dir = BatchManager.get_batch_dir(batch_id)
        batch_id = os.path.basename(str(batch_dir))
        logger.info(f"批次目录: {batch_dir}")
        
        # 统计数据目录和报告输出目录
        stats_dir = os.path.join(batch_dir, "stats")
        reports_dir = os.path.join(batch_dir, "reports")
        
        # 确保目录存在
        os.makedirs(reports_dir, exist_ok=True)
        
        # 检查统计数据目录是否存在
        if not os.path.exists(stats_dir):
            logger.error(f"统计数据目录不存在: {stats_dir}，请先运行步骤4生成统计数据")
            print(f"\n❌ 错误: 统计数据目录不存在: {stats_dir}，请先运行步骤4生成统计数据\n")
            return None
            
        # 创建报告生成器
        report_generator = LLMReportGenerator(batch_id, stats_dir, reports_dir, disable_proxy)
        generated_reports = []
        
        # 根据报告类型生成不同的报告
        if report_type == "all" or report_type == "tag":
            logger.info("生成标签分析报告...")
            tag_report = report_generator.generate_tag_report()
            if tag_report:
                logger.info(f"标签分析报告生成成功: {tag_report}")
                generated_reports.append(("标签分析报告", tag_report))
            else:
                logger.error("标签分析报告生成失败")
                if report_type == "tag":
                    return None
        
        if report_type == "all" or report_type == "trend":
            logger.info("生成趋势分析报告...")
            trend_report = report_generator.generate_trend_report()
            if trend_report:
                logger.info(f"趋势分析报告生成成功: {trend_report}")
                generated_reports.append(("趋势分析报告", trend_report))
            else:
                logger.error("趋势分析报告生成失败")
                if report_type == "trend":
                    return None
                    
        if report_type == "all":
            logger.info("生成综合分析报告...")
            comprehensive_report = report_generator.generate_comprehensive_report()
            if comprehensive_report:
                logger.info(f"综合分析报告生成成功: {comprehensive_report}")
                generated_reports.append(("综合分析报告", comprehensive_report))
            else:
                logger.error("综合分析报告生成失败")
        
        # 如果没有生成任何报告，则返回None
        if not generated_reports:
            logger.error("没有生成任何报告")
            return None
            
        # 更新批次状态
        BatchManager.update_batch_status(batch_id, "reports_generated", "report")
        
        # 返回报告信息
        return {
            "batch_id": batch_id,
            "reports": generated_reports
        }
        
    except Exception as e:
        logger.exception(f"生成LLM分析报告时出错: {e}")
        if batch_id:
            BatchManager.update_batch_status(batch_id, "failed_reports", None)
        return None


class LLMReportGenerator:
    """LLM报告生成器类"""
    
    # 定义调用时间间隔
    CALL_INTERVAL = 0.5  # 秒
    
    def __init__(self, batch_id, stats_dir, reports_dir, disable_proxy=True):
        """
        初始化报告生成器
        
        Args:
            batch_id: 批次ID
            stats_dir: 统计数据目录
            reports_dir: 报告输出目录
            disable_proxy: 是否禁用代理
        """
        self.batch_id = batch_id
        self.stats_dir = stats_dir
        self.reports_dir = reports_dir
        
        # 加载提示词模板
        self.tag_prompt_template = self._load_prompt_template("tag_report")
        self.trend_prompt_template = self._load_prompt_template("trend_report")
        self.comprehensive_prompt_template = self._load_prompt_template("comprehensive_report")
        
        # 初始化LLM客户端
        self.llm_client = LLMClient()
    
    def _load_prompt_template(self, template_name):
        """
        加载指定的提示词模板
        
        Args:
            template_name: 模板名称
            
        Returns:
            str: 提示词模板
        """
        # 默认提示词模板
        default_templates = {
            "tag_report": """

""",
            "trend_report": """

""",
            "comprehensive_report": """

"""
        }
        
        # 检查是否有自定义提示词模板
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 
                                 "config", "templates", f"{template_name}.txt")
        logger.info(f"加载提示词模板: {prompt_path}")
        if os.path.exists(prompt_path):
            try:
                with open(prompt_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                logger.error(f"读取提示词模板失败: {e}")
        else:
            logger.warning(f"未找到提示词模板: {prompt_path}，使用默认模板")
                
        return default_templates.get(template_name, "请提供分析报告。")
    
    def _load_stats_data(self, stats_type):
        """
        加载统计数据
        
        Args:
            stats_type: 统计数据类型
            
        Returns:
            dict or None: 统计数据
        """
        file_path = os.path.join(self.stats_dir, f"{stats_type}_analysis_stats.json")
        if not os.path.exists(file_path):
            logger.error(f"统计数据文件不存在: {file_path}")
            return None
            
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"加载统计数据失败: {e}")
            return None
    
    def _save_report(self, report_text, report_name):
        """
        保存报告
        
        Args:
            report_text: 报告内容
            report_name: 报告名称
            
        Returns:
            str or None: 报告文件路径
        """
        # 确保文件名合法
        safe_name = report_name.replace(" ", "_").replace("/", "_")
        report_path = os.path.join(self.reports_dir, f"{safe_name}.md")
        
        try:
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(report_text)
            logger.info(f"报告已保存至: {report_path}")
            return report_path
        except Exception as e:
            logger.error(f"保存报告失败: {e}")
            return None
    
    def generate_tag_report(self):
        """
        生成标签分析报告
        
        Returns:
            str or None: 成功返回报告文件路径，失败返回None
        """
        # 加载标签统计数据
        tag_stats = self._load_stats_data("tag")
        if not tag_stats:
            return None
            
        # 将JSON数据转换为格式化字符串以插入到提示中
        tag_stats_str = json.dumps(tag_stats, ensure_ascii=False, indent=2)
        
        # logger.info(f"标签统计数据: {tag_stats_str}")

        # 构建提示词
        prompt = self.tag_prompt_template.replace("{{TAG_STATS}}", tag_stats_str)
        
        # 调用LLM生成报告
        logger.info("调用LLM生成标签分析报告...")
        report_text, token_usage = self.llm_client.call_with_retry(prompt)
        
        if not report_text:
            logger.error("LLM返回的报告内容为空")
            return None
            
        # 保存报告
        report_path = self._save_report(report_text, "标签分析报告")
        
        # 记录token使用情况
        self._log_token_usage("标签分析报告", token_usage)
        
        # 等待一段时间，避免频繁调用API
        time.sleep(self.CALL_INTERVAL)
        
        return report_path
        
    def generate_trend_report(self):
        """
        生成趋势分析报告
        
        Returns:
            str or None: 成功返回报告文件路径，失败返回None
        """
        # 加载趋势统计数据
        trend_stats = self._load_stats_data("trend")
        if not trend_stats:
            return None
            
        # 将JSON数据转换为格式化字符串以插入到提示中
        trend_stats_str = json.dumps(trend_stats, ensure_ascii=False, indent=2)
        
        # logger.info(f"趋势统计数据: {trend_stats_str}")

        # 构建提示词
        prompt = self.trend_prompt_template.replace("{{TREND_STATS}}", trend_stats_str)
        
        # 调用LLM生成报告
        logger.info("调用LLM生成趋势分析报告...")
        report_text, token_usage = self.llm_client.call_with_retry(prompt)
        
        if not report_text:
            logger.error("LLM返回的报告内容为空")
            return None
            
        # 保存报告
        report_path = self._save_report(report_text, "趋势分析报告")
        
        # 记录token使用情况
        self._log_token_usage("趋势分析报告", token_usage)
        
        # 等待一段时间，避免频繁调用API
        time.sleep(self.CALL_INTERVAL)
        
        return report_path
        
    def generate_comprehensive_report(self):
        """
        生成综合分析报告
        
        Returns:
            str or None: 成功返回报告文件路径，失败返回None
        """
        # 加载标签和趋势统计数据
        tag_stats = self._load_stats_data("tag")
        trend_stats = self._load_stats_data("trend")
        
        if not tag_stats or not trend_stats:
            logger.error("无法获取全部所需统计数据")
            return None
            
        # 将JSON数据转换为格式化字符串以插入到提示中
        tag_stats_str = json.dumps(tag_stats, ensure_ascii=False, indent=2)
        trend_stats_str = json.dumps(trend_stats, ensure_ascii=False, indent=2)
            
        # 构建提示词
        prompt = self.comprehensive_prompt_template.replace("{{TAG_STATS}}", tag_stats_str).replace("{{TREND_STATS}}", trend_stats_str)
        
        logger.info(f"comprehensive_prompt: {prompt}")
        # 调用LLM生成报告
        logger.info("调用LLM生成综合分析报告...")
        report_text, token_usage = self.llm_client.call_with_retry(prompt)
        
        if not report_text:
            logger.error("LLM返回的报告内容为空")
            return None
            
        # 保存报告
        report_path = self._save_report(report_text, "综合分析报告")
        
        # 记录token使用情况
        self._log_token_usage("综合分析报告", token_usage)
        
        return report_path
        
    def _log_token_usage(self, report_type, token_usage):
        """
        记录token使用情况
        
        Args:
            report_type: 报告类型
            token_usage: token使用情况字典
        """
        try:
            # 创建记录文件
            log_path = os.path.join(self.reports_dir, "token_usage.json")
            
            # 读取现有记录（如果存在）
            existing_data = {}
            if os.path.exists(log_path):
                try:
                    with open(log_path, 'r', encoding='utf-8') as f:
                        existing_data = json.load(f)
                except:
                    pass
            
            # 更新记录
            existing_data[report_type] = token_usage
            
            # 保存记录
            with open(log_path, 'w', encoding='utf-8') as f:
                json.dump(existing_data, f, ensure_ascii=False, indent=2)
                
            # 添加到批次元数据
            try:
                metadata = BatchManager.get_batch_metadata(self.batch_id)
                if 'report_token_usage' not in metadata:
                    metadata['report_token_usage'] = {}
                
                metadata['report_token_usage'][report_type] = token_usage
                
                batch_dir = BatchManager.get_batch_dir(self.batch_id)
                with open(os.path.join(batch_dir, "metadata.json"), "w", encoding="utf-8") as f:
                    json.dump(metadata, f, sort_keys=True, indent=2, ensure_ascii=False)
                    
            except Exception as e:
                logger.error(f"更新批次元数据中的token使用情况失败: {e}")
                
        except Exception as e:
            logger.error(f"记录token使用情况失败: {e}")


# 测试代码
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 获取最新批次并生成报告
    result = generate_llm_reports()
    
    if result:
        print(f"\n✅ LLM报告生成成功! 批次ID: {result['batch_id']}")
        for report_name, report_path in result['reports']:
            print(f"{report_name}: {report_path}")
    else:
        print("\n❌ LLM报告生成失败!\n")