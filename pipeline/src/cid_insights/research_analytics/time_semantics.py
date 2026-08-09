from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from cid_insights.contracts.research_analytics import Period, TemporalSemantics

REPORTING_TIMEZONE = ZoneInfo("Asia/Shanghai")


def temporal_semantics() -> TemporalSemantics:
    return TemporalSemantics(
        observed_at_semantics="CID 获取到某个公开来源状态的时间。",
        change_detected_at_semantics="CID 确认结构化资产变化的系统时间。",
        project_event_at_semantics="仅在公开证据明确提供时记录的发布、开源或版本事件时间。",
        public_interpretation=(
            "时间趋势描述不同类型项目在上游新增收录样本中的构成变化，"
            "不代表项目创建率、市场规模或商业增长。"
        ),
    )


def reporting_date(generated_at: datetime) -> date:
    if generated_at.tzinfo is None:
        return generated_at.date()
    return generated_at.astimezone(REPORTING_TIMEZONE).date()


def _week_start(value: date) -> date:
    return value - timedelta(days=value.weekday())


def _month_start(value: date) -> date:
    return value.replace(day=1)


def _next_month(value: date) -> date:
    return (value.replace(day=28) + timedelta(days=4)).replace(day=1)


def _period(*, grain: str, start: date, end: date, today: date) -> Period:
    observed_end = min(end, today)
    observed_days = max((observed_end - start).days + 1, 1)
    total_days = (end - start).days + 1
    status = "closed" if today > end else "partial"
    if grain == "iso_week":
        iso_year, iso_week, _ = start.isocalendar()
        period_id = f"{iso_year}-W{iso_week:02d}"
    else:
        period_id = start.strftime("%Y-%m")
    return Period(
        period_id=period_id,
        grain=grain,
        start=start,
        end=end,
        status=status,
        observed_days=total_days if status == "closed" else observed_days,
        total_days=total_days,
    )


def build_periods(*, dates: list[date], generated_at: datetime, grain: str) -> list[Period]:
    if not dates:
        return []
    today = reporting_date(generated_at)
    if grain == "iso_week":
        cursor = _week_start(min(dates))
        final_start = _week_start(max(max(dates), today))
        periods = []
        while cursor <= final_start:
            periods.append(
                _period(grain=grain, start=cursor, end=cursor + timedelta(days=6), today=today)
            )
            cursor += timedelta(days=7)
        return periods
    if grain == "calendar_month":
        cursor = _month_start(min(dates))
        final_start = _month_start(max(max(dates), today))
        periods = []
        while cursor <= final_start:
            end = cursor.replace(day=calendar.monthrange(cursor.year, cursor.month)[1])
            periods.append(_period(grain=grain, start=cursor, end=end, today=today))
            cursor = _next_month(cursor)
        return periods
    raise ValueError(f"unsupported period grain: {grain}")
