from __future__ import annotations

import html
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from cid_insights.contracts.analysis import AgentRun, AnalysisJob, ProjectAnalysis
from cid_insights.contracts.review import AutomatedReviewDecision
from cid_insights.workflows.run_status import RunInspection, inspect_runs

ReviewItemState = Literal["review_required", "rejected"]


@dataclass(frozen=True)
class OwnerReviewItem:
    run_id: str
    job_id: str
    state: ReviewItemState
    project_id: str
    project_name: str
    developer_name: str
    project_url: str
    one_sentence: str
    reasons: tuple[str, ...]
    agent: str
    model: str
    analysis_confidence: float | None
    evidence_coverage: float | None
    job_directory: str
    output_directory: str
    resume_command: str


def _load_json_object(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _load_job(job_directory: Path) -> AnalysisJob | None:
    path = job_directory / "analysis-job.json"
    try:
        return AnalysisJob.model_validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, ValueError, OSError):
        return None


def _load_analysis(output_directory: Path) -> ProjectAnalysis | None:
    path = output_directory / "project-analysis.json"
    try:
        return ProjectAnalysis.model_validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, ValueError, OSError):
        return None


def _load_agent_run(output_directory: Path) -> AgentRun | None:
    path = output_directory / "agent-run.json"
    try:
        return AgentRun.model_validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, ValueError, OSError):
        return None


def _load_decision(output_directory: Path) -> AutomatedReviewDecision | None:
    path = output_directory / "review-decision.json"
    try:
        return AutomatedReviewDecision.model_validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, ValueError, OSError):
        return None


def _review_reasons(
    *,
    job_directory: Path,
    analysis: ProjectAnalysis | None,
    decision: AutomatedReviewDecision | None,
) -> tuple[str, ...]:
    if decision is not None and decision.reasons:
        return tuple(decision.reasons)
    if analysis is not None and analysis.quality.review_reasons:
        return tuple(analysis.quality.review_reasons)
    processing_error = _load_json_object(job_directory / "processing-error.json")
    error_type = processing_error.get("error_type")
    if isinstance(error_type, str):
        return (f"{error_type}：详细错误仅保留在本地 processing-error.json 中。",)
    return ("需要人工检查任务输出和自动校验结果。",)


def _review_item(
    *,
    run_directory: Path,
    job_directory: Path,
    state: ReviewItemState,
) -> OwnerReviewItem:
    output_directory = job_directory / "output"
    job = _load_job(job_directory)
    analysis = _load_analysis(output_directory)
    agent_run = _load_agent_run(output_directory)
    decision = _load_decision(output_directory)
    source_record = job.source_record if job is not None else None
    project_id = (
        job.project_id
        if job is not None
        else analysis.project_id
        if analysis is not None
        else job_directory.name
    )
    project_name = (
        analysis.identity.project_name
        if analysis is not None
        else source_record.name
        if source_record is not None
        else job_directory.name
    )
    developer_name = (
        analysis.identity.developer_name
        if analysis is not None
        else source_record.developer
        if source_record is not None
        else "未记录"
    )
    project_url_value = (
        analysis.identity.primary_url
        if analysis is not None and analysis.identity.primary_url is not None
        else source_record.project_url
        if source_record is not None
        else None
    )
    one_sentence = (
        analysis.editorial.one_sentence
        if analysis is not None
        else source_record.description
        if source_record is not None and source_record.description
        else "尚无可读取的项目分析摘要。"
    )
    run_path = run_directory.as_posix()
    return OwnerReviewItem(
        run_id=run_directory.name,
        job_id=job_directory.name,
        state=state,
        project_id=project_id,
        project_name=project_name,
        developer_name=developer_name,
        project_url=str(project_url_value) if project_url_value is not None else "未记录",
        one_sentence=one_sentence,
        reasons=_review_reasons(
            job_directory=job_directory,
            analysis=analysis,
            decision=decision,
        ),
        agent=agent_run.agent if agent_run is not None else "未记录",
        model=agent_run.model if agent_run is not None else "未记录",
        analysis_confidence=(
            analysis.quality.analysis_confidence if analysis is not None else None
        ),
        evidence_coverage=analysis.quality.evidence_coverage if analysis is not None else None,
        job_directory=job_directory.as_posix(),
        output_directory=output_directory.as_posix(),
        resume_command=(
            "uv run python -m cid_insights resume-review "
            f'--run-directory "{run_path}" '
            f'--job-id "{job_directory.name}" '
            '--note "<说明复核内容和修改>"'
        ),
    )


def collect_owner_review_items(runs_root: Path) -> list[OwnerReviewItem]:
    if not runs_root.exists():
        return []
    items: list[OwnerReviewItem] = []
    for run_directory in sorted(
        path for path in runs_root.iterdir() if path.is_dir() and not path.is_symlink()
    ):
        locations: tuple[tuple[Path, ReviewItemState], ...] = (
            (run_directory / "review-queue", "review_required"),
            (run_directory / "jobs" / "failed", "rejected"),
        )
        for root, state in locations:
            if not root.is_dir():
                continue
            for job_directory in sorted(
                path for path in root.iterdir() if path.is_dir() and not path.is_symlink()
            ):
                items.append(
                    _review_item(
                        run_directory=run_directory,
                        job_directory=job_directory,
                        state=state,
                    )
                )
    return items


def _escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def _format_ratio(value: float | None) -> str:
    return "未记录" if value is None else f"{value:.0%}"


def _run_rows(runs: list[RunInspection]) -> str:
    if not runs:
        return '<p class="empty">当前没有未完成运行。</p>'
    rows = []
    for run in runs:
        counts = run.actual_job_counts
        rows.append(
            "<tr>"
            f"<td><code>{_escape(run.run_id)}</code></td>"
            f"<td>{_escape(run.run_kind.value)}</td>"
            f"<td>{_escape(run.phase.value if run.phase is not None else 'unknown')}</td>"
            f"<td>{counts.get('pending', 0)}</td>"
            f"<td>{counts.get('review_required', 0)}</td>"
            f"<td>{counts.get('rejected', 0)}</td>"
            f"<td>{counts.get('approved', 0)}</td>"
            f"<td><strong>{_escape(run.recommended_action.value)}</strong></td>"
            "</tr>"
        )
    return (
        '<div class="table-scroll"><table><thead><tr>'
        "<th>运行</th><th>类型</th><th>阶段</th><th>待研究</th>"
        "<th>待复核</th><th>Rejected</th><th>已批准</th><th>建议动作</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def _item_card(item: OwnerReviewItem) -> str:
    state_label = "待人工复核" if item.state == "review_required" else "校验未通过"
    reasons = "".join(f"<li>{_escape(reason)}</li>" for reason in item.reasons)
    return f"""
    <article class="review-card">
      <header>
        <div>
          <span class="state state--{_escape(item.state)}">{state_label}</span>
          <h3>{_escape(item.project_name)}</h3>
          <p class="identity">{_escape(item.developer_name)} ·
            <code>{_escape(item.project_id)}</code></p>
        </div>
        <div class="score">
          <span>分析置信度 <strong>{_format_ratio(item.analysis_confidence)}</strong></span>
          <span>证据覆盖 <strong>{_format_ratio(item.evidence_coverage)}</strong></span>
        </div>
      </header>
      <p class="summary">{_escape(item.one_sentence)}</p>
      <dl>
        <div><dt>Agent / Model</dt><dd>{_escape(item.agent)} · {_escape(item.model)}</dd></div>
        <div><dt>项目入口</dt><dd>{_escape(item.project_url)}</dd></div>
        <div><dt>Run / Job</dt><dd><code>{_escape(item.run_id)} /
          {_escape(item.job_id)}</code></dd></div>
      </dl>
      <section>
        <h4>需要检查</h4>
        <ul>{reasons}</ul>
      </section>
      <section class="files">
        <h4>本地文件</h4>
        <code>{_escape(item.output_directory)}</code>
      </section>
      <section class="command">
        <h4>修正文件并完成复核后执行</h4>
        <pre><code>{_escape(item.resume_command)}</code></pre>
      </section>
    </article>
    """


def render_owner_review_workspace(
    runs_root: Path,
    *,
    generated_at: datetime | None = None,
) -> str:
    generated = generated_at or datetime.now(timezone.utc)
    inspection = inspect_runs(runs_root=runs_root, active_only=True, limit=100)
    items = collect_owner_review_items(runs_root)
    review_count = sum(item.state == "review_required" for item in items)
    rejected_count = sum(item.state == "rejected" for item in items)
    cards = (
        "".join(_item_card(item) for item in items)
        if items
        else """
        <div class="empty empty--success">
          <strong>当前没有待人工复核或 rejected 项。</strong>
          <span>未研究的 pending Job 不会被误列为人工复核任务。</span>
        </div>
        """
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="referrer" content="no-referrer" />
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; style-src 'unsafe-inline';
          base-uri 'none'; form-action 'none'" />
  <title>CID Insights · Owner 复核工作台</title>
  <style>
    :root {{ color-scheme: light; --paper:#f4f1e9; --surface:#fffef9; --ink:#1d211f;
      --muted:#66706b; --line:#d9d8d0; --blue:#315e85; --amber:#9c641e; --red:#a3443e; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; background:var(--paper); color:var(--ink);
      font:14px/1.55 Inter, ui-sans-serif, system-ui, sans-serif; }}
    main {{ width:min(1180px, calc(100% - 32px)); margin:0 auto; padding:48px 0 80px; }}
    h1,h2,h3,h4,p {{ margin-top:0; }}
    h1 {{ max-width:1100px; margin-bottom:12px; font-size:clamp(34px,6vw,64px); line-height:1.02; }}
    h2 {{ margin-bottom:8px; font-size:24px; }}
    h3 {{ margin:10px 0 4px; font-size:24px; }}
    h4 {{ margin-bottom:8px; font-size:12px; letter-spacing:.06em; text-transform:uppercase; }}
    .eyebrow {{ color:var(--blue); font:700 11px/1.2 ui-monospace, monospace;
      letter-spacing:.1em; text-transform:uppercase; }}
    .lede {{ max-width:760px; color:var(--muted); font-size:16px; }}
    .notice {{ margin:24px 0; padding:12px 16px; border:1px solid #e2cfa9;
      background:#fff7e8; color:#65491d; }}
    .metrics {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr));
      gap:1px; margin:28px 0; border:1px solid var(--line); background:var(--line); }}
    .metrics div {{ min-height:110px; padding:18px; background:var(--surface); }}
    .metrics span {{ display:block; color:var(--muted); font-size:12px; }}
    .metrics strong {{ display:block; margin-top:8px; font-size:34px; font-weight:560; }}
    .section {{ margin-top:34px; }}
    .table-scroll {{ overflow-x:auto; border:1px solid var(--line); background:var(--surface); }}
    table {{ width:100%; border-collapse:collapse; white-space:nowrap; }}
    th,td {{ padding:11px 14px; border-bottom:1px solid var(--line); text-align:left; }}
    th {{ color:var(--muted); font-size:11px; font-weight:600; }}
    code,pre {{ font-family:ui-monospace, SFMono-Regular, Consolas, monospace; }}
    .review-list {{ display:grid; gap:16px; }}
    .review-card {{ padding:24px; border:1px solid var(--line); background:var(--surface); }}
    .review-card > header {{ display:flex; justify-content:space-between; gap:24px; }}
    .identity,.summary,dd {{ color:var(--muted); }}
    .score {{ display:grid; align-content:start; gap:8px; min-width:180px; }}
    .score span {{ display:flex; justify-content:space-between; gap:16px; color:var(--muted); }}
    .state {{ display:inline-flex; padding:4px 8px; border:1px solid currentColor;
      font-size:11px; }}
    .state--review_required {{ color:var(--amber); }}
    .state--rejected {{ color:var(--red); }}
    dl {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:1px;
      margin:20px 0; background:var(--line); }}
    dl div {{ min-width:0; padding:12px; background:#faf9f4; }}
    dt {{ color:var(--muted); font-size:11px; }}
    dd {{ margin:4px 0 0; overflow-wrap:anywhere; }}
    .files code {{ display:block; overflow-wrap:anywhere; }}
    pre {{ margin:0; padding:12px; overflow-x:auto; border:1px solid var(--line);
      background:#f5f5f1; }}
    .empty {{ display:grid; gap:5px; padding:24px; border:1px solid var(--line);
      background:var(--surface); }}
    .empty--success {{ border-left:4px solid #587a5e; }}
    .empty span,.timestamp {{ color:var(--muted); }}
    footer {{ margin-top:36px; padding-top:18px; border-top:1px solid var(--line); }}
    @media (max-width:760px) {{
      main {{ width:min(100% - 20px,1180px); padding-top:28px; }}
      .metrics {{ grid-template-columns:1fr 1fr; }}
      .review-card > header {{ display:grid; }}
      dl {{ grid-template-columns:1fr; }}
    }}
    @media (max-width:420px) {{ .metrics {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
<main>
  <header>
    <p class="eyebrow">Local owner workspace</p>
    <h1>复核异常，而不是翻找目录。</h1>
    <p class="lede">本页只读取本地运行目录，汇总待人工复核与 rejected 项；不修改分析、
      不绕过质量门槛，也不会进入公共 Serving 或 Git。</p>
  </header>
  <div class="notice">先修正任务输出文件，再运行页面给出的 <code>resume-review</code> 命令；
    任务仍会重新经过完整 Schema、证据、Taxonomy 与模型来源校验。</div>
  <section class="metrics" aria-label="复核工作台摘要">
    <div><span>未完成运行</span><strong>{inspection.active_run_count}</strong></div>
    <div><span>待人工复核</span><strong>{review_count}</strong></div>
    <div><span>Rejected</span><strong>{rejected_count}</strong></div>
    <div><span>需 Owner 关注运行</span><strong>{inspection.attention_run_count}</strong></div>
  </section>
  <section class="section" aria-labelledby="runs-heading">
    <p class="eyebrow">Run inventory</p>
    <h2 id="runs-heading">当前未完成运行</h2>
    {_run_rows(inspection.runs)}
  </section>
  <section class="section" aria-labelledby="review-heading">
    <p class="eyebrow">Review queue</p>
    <h2 id="review-heading">需要人工判断的任务</h2>
    <div class="review-list">{cards}</div>
  </section>
  <footer>
    <span class="timestamp">生成时间：{_escape(generated.isoformat())} · 数据源：
      <code>{_escape(runs_root.as_posix())}</code></span>
  </footer>
</main>
</body>
</html>
"""


def write_owner_review_workspace(
    *,
    runs_root: Path,
    output_path: Path,
    generated_at: datetime | None = None,
) -> Path:
    rendered = render_owner_review_workspace(runs_root, generated_at=generated_at)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.name}.tmp")
    temporary_path.write_text(rendered, encoding="utf-8")
    temporary_path.replace(output_path)
    return output_path
