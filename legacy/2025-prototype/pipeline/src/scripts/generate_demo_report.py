#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
演示报告生成脚本
此脚本用于生成演示报告，不依赖于实际数据分析结果
"""

import os
import json
import logging
import argparse
from pathlib import Path

from src.analysis.report_generator import ReportGenerator
from src.config.settings import BatchManager

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 演示数据 - 标签分析模板
DEMO_TAG_TEMPLATE = {
    "tag_analysis_time": "2023-06-15 12:30:45",
    "total_projects": 1254,
    "domain_tags": {
        "工具应用": 312,
        "开发辅助": 287,
        "内容创作": 198,
        "社交社区": 143,
        "生产力": 132,
        "学习教育": 98,
        "人工智能": 85,
        "数据分析": 76,
        "娱乐休闲": 64,
        "电子商务": 59
    },
    "user_tags": {
        "开发者": 456,
        "普通用户": 387,
        "内容创作者": 198,
        "学生": 143,
        "企业用户": 98,
        "教育工作者": 76,
        "设计师": 68,
        "研究人员": 53,
        "游戏玩家": 42,
        "自由职业者": 35
    },
    "scenario_tags": {
        "日常工作": 345,
        "代码开发": 321,
        "内容创作": 268,
        "学习": 187,
        "社交沟通": 154,
        "数据处理": 132,
        "项目管理": 89,
        "设计": 76,
        "娱乐": 65,
        "购物": 43
    },
    "functionality_tags": {
        "自动化工具": 287,
        "数据处理": 234,
        "内容生成": 189,
        "信息聚合": 167,
        "API服务": 143,
        "学习辅助": 112,
        "效率提升": 98,
        "社交网络": 87,
        "AI应用": 76,
        "开发框架": 65
    },
    "tech_stack_tags": {
        "Python": 312,
        "JavaScript": 287,
        "Web技术": 234,
        "React": 176,
        "Node.js": 154,
        "移动应用": 143,
        "机器学习": 112,
        "数据库": 98,
        "Vue.js": 87,
        "Go": 76
    },
    "tag_correlation": {
        "人工智能 x Python": 0.87,
        "内容创作 x JavaScript": 0.76,
        "工具应用 x Node.js": 0.72,
        "社交社区 x Web技术": 0.68,
        "开发辅助 x 开发者": 0.92,
        "数据分析 x 数据处理": 0.89,
        "生产力 x 效率提升": 0.85,
        "教育工作者 x 学习辅助": 0.78,
        "设计师 x 设计": 0.91,
        "自由职业者 x API服务": 0.67
    }
}

# 演示数据 - 趋势分析模板
DEMO_TREND_TEMPLATE = {
    "trend_analysis_time": "2023-06-15 15:45:30",
    "total_projects": 1254,
    "date_range": "2018-01 to 2023-06",
    "monthly_trends": {
        "2018": {"01": 18, "02": 23, "03": 19, "04": 25, "05": 28, "06": 32,
                 "07": 30, "08": 27, "09": 35, "10": 38, "11": 42, "12": 40},
        "2019": {"01": 45, "02": 43, "03": 48, "04": 52, "05": 49, "06": 56,
                 "07": 54, "08": 59, "09": 63, "10": 67, "11": 71, "12": 69},
        "2020": {"01": 74, "02": 72, "03": 78, "04": 83, "05": 87, "06": 92,
                 "07": 95, "08": 98, "09": 103, "10": 108, "11": 112, "12": 116},
        "2021": {"01": 121, "02": 125, "03": 132, "04": 136, "05": 142, "06": 145,
                 "07": 149, "08": 154, "09": 158, "10": 163, "11": 168, "12": 174},
        "2022": {"01": 179, "02": 185, "03": 192, "04": 198, "05": 205, "06": 212,
                 "07": 218, "08": 225, "09": 231, "10": 237, "11": 243, "12": 250},
        "2023": {"01": 256, "02": 263, "03": 271, "04": 278, "05": 285, "06": 301}
    },
    "ai_project_trends": {
        "2018": 12,
        "2019": 24,
        "2020": 45,
        "2021": 89,
        "2022": 143,
        "2023": 187
    },
    "tech_stack_trends": {
        "Python": {"2018": 45, "2019": 78, "2020": 134, "2021": 187, "2022": 245, "2023": 312},
        "JavaScript": {"2018": 67, "2019": 98, "2020": 145, "2021": 198, "2022": 243, "2023": 287},
        "Web技术": {"2018": 54, "2019": 87, "2020": 132, "2021": 165, "2022": 198, "2023": 234},
        "React": {"2018": 32, "2019": 65, "2020": 98, "2021": 123, "2022": 154, "2023": 176},
        "Node.js": {"2018": 29, "2019": 56, "2020": 87, "2021": 112, "2022": 134, "2023": 154},
        "移动应用": {"2018": 42, "2019": 67, "2020": 89, "2021": 108, "2022": 126, "2023": 143},
        "机器学习": {"2018": 21, "2019": 43, "2020": 65, "2021": 82, "2022": 97, "2023": 112},
        "数据库": {"2018": 18, "2019": 32, "2020": 54, "2021": 67, "2022": 86, "2023": 98},
        "Vue.js": {"2018": 15, "2019": 28, "2020": 43, "2021": 59, "2022": 74, "2023": 87},
        "Go": {"2018": 8, "2019": 19, "2020": 32, "2021": 45, "2022": 61, "2023": 76}
    },
    "domain_trends": {
        "工具应用": {"2018": 68, "2019": 112, "2020": 165, "2021": 213, "2022": 267, "2023": 312},
        "开发辅助": {"2018": 52, "2019": 89, "2020": 134, "2021": 187, "2022": 243, "2023": 287},
        "内容创作": {"2018": 34, "2019": 65, "2020": 98, "2021": 132, "2022": 165, "2023": 198},
        "社交社区": {"2018": 29, "2019": 54, "2020": 78, "2021": 98, "2022": 121, "2023": 143},
        "生产力": {"2018": 23, "2019": 45, "2020": 67, "2021": 89, "2022": 112, "2023": 132},
        "学习教育": {"2018": 15, "2019": 32, "2020": 49, "2021": 65, "2022": 83, "2023": 98},
        "人工智能": {"2018": 8, "2019": 21, "2020": 35, "2021": 48, "2022": 67, "2023": 85},
        "数据分析": {"2018": 12, "2019": 26, "2020": 38, "2021": 53, "2022": 64, "2023": 76},
        "娱乐休闲": {"2018": 14, "2019": 25, "2020": 37, "2021": 46, "2022": 55, "2023": 64},
        "电子商务": {"2018": 10, "2019": 19, "2020": 28, "2021": 37, "2022": 48, "2023": 59}
    },
    "growth_rates": {
        "overall": {"2019": 65.3, "2020": 45.2, "2021": 33.7, "2022": 28.9, "2023": 21.4},
        "ai_projects": {"2019": 100.0, "2020": 87.5, "2021": 97.8, "2022": 60.7, "2023": 30.8}
    }
}

def setup_demo_files(output_dir):
    """设置演示文件"""
    # 创建目录
    stats_dir = os.path.join(output_dir, "stats")
    reports_dir = os.path.join(output_dir, "reports")
    os.makedirs(stats_dir, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)
    
    # 保存标签分析模板
    tag_template_path = os.path.join(stats_dir, "tag_analysis_report_template.json")
    with open(tag_template_path, 'w', encoding='utf-8') as f:
        json.dump(DEMO_TAG_TEMPLATE, f, ensure_ascii=False, indent=2)
    
    # 保存趋势分析模板
    trend_template_path = os.path.join(stats_dir, "trend_analysis_report_template.json")
    with open(trend_template_path, 'w', encoding='utf-8') as f:
        json.dump(DEMO_TREND_TEMPLATE, f, ensure_ascii=False, indent=2)
    
    return stats_dir, reports_dir

def generate_demo_reports(output_dir=None, report_type="all"):
    """生成演示报告"""
    # 如果没有指定输出目录，则创建临时批次
    if not output_dir:
        # 创建临时批次
        batch_id = BatchManager.create_batch()
        output_dir = BatchManager.get_batch_dir(batch_id)
        BatchManager.update_batch_status(batch_id, "demo", "setup_demo")
    
    # 设置演示文件
    stats_dir, reports_dir = setup_demo_files(output_dir)
    
    # 创建报告生成器
    report_generator = ReportGenerator(output_dir)
    
    # 根据报告类型生成报告
    if report_type == "all" or report_type == "comprehensive":
        logger.info("正在生成综合演示报告...")
        report_file = report_generator.generate_comprehensive_report()
        if report_file:
            logger.info(f"综合演示报告已生成: {report_file}")
            return report_file
        else:
            logger.error("演示报告生成失败")
            return None
    
    elif report_type == "tag":
        logger.info("正在生成标签分析演示报告...")
        report_file = report_generator.generate_tag_analysis_report()
        if report_file:
            logger.info(f"标签分析演示报告已生成: {report_file}")
            return report_file
        else:
            logger.error("标签分析演示报告生成失败")
            return None
    
    elif report_type == "trend":
        logger.info("正在生成趋势分析演示报告...")
        report_file = report_generator.generate_trend_analysis_report()
        if report_file:
            logger.info(f"趋势分析演示报告已生成: {report_file}")
            return report_file
        else:
            logger.error("趋势分析演示报告生成失败")
            return None
    
    else:
        logger.error(f"不支持的报告类型: {report_type}")
        return None

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='生成演示报告')
    parser.add_argument('--output-dir', help='输出目录，不指定则使用临时批次')
    parser.add_argument('--type', choices=['tag', 'trend', 'comprehensive', 'all'], 
                      default='all', help='报告类型')
    
    args = parser.parse_args()
    
    report_file = generate_demo_reports(args.output_dir, args.type)
    
    if report_file:
        print(f"\n演示报告已生成: {report_file}\n")
        print("要查看报告，使用以下命令:")
        print(f"cat {report_file}")
        print("\n或者使用支持Markdown的工具打开报告文件。")
        print("\n您也可以使用以下命令查看所有批次:")
        print("python -m src.cli list")
    
    return 0

if __name__ == "__main__":
    main() 