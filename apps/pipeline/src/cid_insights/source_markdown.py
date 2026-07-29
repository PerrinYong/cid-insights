from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from cid_insights.contracts.source import (
    IssueSeverity,
    ParsedSourceSnapshot,
    ProjectStatus,
    SourceFileSnapshot,
    SourceParseIssue,
    SourceRecord,
    UpstreamSnapshot,
)
from cid_insights.identity import (
    canonicalize_public_url,
    create_developer_id,
    create_project_id,
    stable_identifier,
)

DATE_HEADING = re.compile(
    r"^###\s*(?P<year>\d{4})\s*年\s*(?P<month>\d{1,2})\s*月\s*"
    r"(?P<day>\d{1,2})\s*(?:日|号)?\s*添加\s*$"
)
DEVELOPER_HEADING = re.compile(r"^####\s+(?P<body>.+?)\s*$")
PROJECT_BULLET = re.compile(r"^\s*[*+-]\s+:(?P<status>[a-zA-Z0-9_]+):\s*(?P<body>.+?)\s*$")
LOCATION_SUFFIX = re.compile(
    r"^(?P<name>.*?)(?:\((?P<ascii_location>[^()]*)\)|（(?P<cjk_location>[^（）]*)）)\s*$"
)
BARE_DOMAIN = re.compile(
    r"(?<![a-z0-9@.-])"
    r"(?P<domain>(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63})"
    r"(?![a-z0-9.-])",
    re.IGNORECASE,
)
NON_PUBLIC_BARE_DOMAIN_SUFFIXES = (
    ".example",
    ".home",
    ".internal",
    ".invalid",
    ".lan",
    ".local",
    ".localdomain",
    ".localhost",
    ".onion",
    ".test",
)

STATUS_BY_TOKEN = {
    "white_check_mark": ProjectStatus.ACTIVE,
    "clock8": ProjectStatus.DEVELOPING,
    "x": ProjectStatus.CLOSED,
}


@dataclass(frozen=True)
class MarkdownLink:
    label: str
    url: str
    start: int
    end: int


@dataclass(frozen=True)
class DeveloperContext:
    line_number: int
    name: str
    location: str | None
    github_url: str | None
    links: list[str]
    developer_id: str
    raw_markdown: str
    invalid_links: list[str]


def _find_markdown_links(value: str) -> list[MarkdownLink]:
    links: list[MarkdownLink] = []
    cursor = 0
    while cursor < len(value):
        label_start = value.find("[", cursor)
        if label_start < 0:
            break
        label_end = value.find("]", label_start + 1)
        if label_end < 0 or label_end + 1 >= len(value) or value[label_end + 1] != "(":
            cursor = label_start + 1
            continue

        url_start = label_end + 2
        depth = 1
        position = url_start
        while position < len(value) and depth:
            if value[position] == "(":
                depth += 1
            elif value[position] == ")":
                depth -= 1
            position += 1
        if depth:
            break

        links.append(
            MarkdownLink(
                label=value[label_start + 1 : label_end].strip(),
                url=value[url_start : position - 1].strip(),
                start=label_start,
                end=position,
            )
        )
        cursor = position
    return links


def _find_project_links(value: str) -> list[MarkdownLink]:
    markdown_links = _find_markdown_links(value)
    if markdown_links:
        return markdown_links

    bare_domain = BARE_DOMAIN.search(value)
    if bare_domain is None:
        return []
    domain = bare_domain.group("domain")
    if domain.casefold().endswith(NON_PUBLIC_BARE_DOMAIN_SUFFIXES):
        return []
    return [
        MarkdownLink(
            label=domain,
            url=domain,
            start=bare_domain.start("domain"),
            end=bare_domain.end("domain"),
        )
    ]


def _coerce_public_url(value: str) -> tuple[str, bool]:
    stripped_value = value.strip()
    repaired_value = stripped_value
    if re.match(r"^https?:[^/]", repaired_value, re.IGNORECASE):
        repaired_value = re.sub(
            r"^(https?):",
            lambda match: f"{match.group(1)}://",
            repaired_value,
            count=1,
            flags=re.IGNORECASE,
        )
    elif re.match(r"^https?//", repaired_value, re.IGNORECASE):
        repaired_value = re.sub(
            r"^(https?)//",
            lambda match: f"{match.group(1)}://",
            repaired_value,
            count=1,
            flags=re.IGNORECASE,
        )
    elif re.match(r"^[a-z0-9.-]+\.[a-z]{2,}(?:/.*)?$", repaired_value, re.IGNORECASE):
        repaired_value = f"https://{repaired_value}"

    canonicalize_public_url(repaired_value)
    return repaired_value, repaired_value != stripped_value


def _parse_developer_context(
    *,
    source_id: str,
    line_number: int,
    raw_markdown: str,
) -> DeveloperContext:
    match = DEVELOPER_HEADING.match(raw_markdown)
    if not match:
        raise ValueError("not a developer heading")
    body = match.group("body")
    links = _find_markdown_links(body)
    identity_text = body[: links[0].start] if links else body
    identity_text = re.sub(r"\s*[-—]\s*$", "", identity_text).strip()
    location_match = LOCATION_SUFFIX.match(identity_text)
    if location_match:
        developer_name = location_match.group("name").strip()
        developer_location = (
            location_match.group("ascii_location") or location_match.group("cjk_location") or ""
        ).strip() or None
    else:
        developer_name = identity_text
        developer_location = None
    public_links = []
    invalid_links = []
    repaired_links_by_raw_url: dict[str, str] = {}
    for link in links:
        try:
            repaired_url, _ = _coerce_public_url(link.url)
        except ValueError:
            invalid_links.append(link.url)
        else:
            public_links.append(repaired_url)
            repaired_links_by_raw_url[link.url] = repaired_url
    github_url = next(
        (
            repaired_links_by_raw_url[link.url]
            for link in links
            if link.url in repaired_links_by_raw_url
            and (
                "github" in link.label.casefold()
                or re.match(
                    r"^https?://(?:www\.)?github\.com/[^/]+/?$",
                    repaired_links_by_raw_url[link.url],
                    re.IGNORECASE,
                )
            )
        ),
        None,
    )
    if not developer_name and github_url:
        developer_name = urlsplit(github_url).path.strip("/").split("/", maxsplit=1)[0]
    if not developer_name:
        raise ValueError("developer name is empty and cannot be inferred")
    return DeveloperContext(
        line_number=line_number,
        name=developer_name,
        location=developer_location,
        github_url=github_url,
        links=public_links,
        developer_id=create_developer_id(
            source_id=source_id,
            developer_name=developer_name,
            github_url=github_url,
            developer_links=public_links,
        ),
        raw_markdown=raw_markdown,
        invalid_links=invalid_links,
    )


def _parse_project_body(body: str) -> tuple[str, str, str, list[str]]:
    links = _find_project_links(body)
    if not links:
        raise ValueError("project entry has no public link")
    if links[0].start == 0:
        project_name = links[0].label
        description_start = links[0].end
        more_information_urls = [link.url for link in links[1:]]
    else:
        project_name = body[: links[0].start].strip().rstrip("(").strip()
        if not project_name:
            raise ValueError("project entry must begin with a linked project name")
        description_start = links[-1].end
        more_information_urls = [link.url for link in links[1:]]
    if not project_name:
        raise ValueError("project entry must begin with a linked project name")
    project_link = links[0]
    remaining = body[description_start:].strip().lstrip(")").strip()
    remaining = re.sub(r"^[：:]\s*", "", remaining).strip()
    project_url, _ = _coerce_public_url(project_link.url)
    return (
        project_name,
        project_url,
        remaining,
        more_information_urls,
    )


def _issue(
    *,
    source_file: SourceFileSnapshot,
    line_number: int,
    severity: IssueSeverity,
    code: str,
    message: str,
    raw_markdown: str,
) -> SourceParseIssue:
    return SourceParseIssue(
        issue_id=stable_identifier(
            "issue",
            source_file.source_id,
            str(line_number),
            code,
            raw_markdown,
        ),
        source_id=source_file.source_id,
        source_path=source_file.source_path,
        line_number=line_number,
        severity=severity,
        code=code,
        message=message,
        raw_markdown=raw_markdown,
    )


def _record_from_lines(
    *,
    snapshot: UpstreamSnapshot,
    source_file: SourceFileSnapshot,
    collected_on: date | None,
    developer: DeveloperContext,
    line_start: int,
    lines: list[str],
    occurrence: int,
) -> SourceRecord:
    bullet_match = PROJECT_BULLET.match(lines[0])
    if not bullet_match:
        raise ValueError("not a project entry")
    project_name, project_url, description, more_information_urls = _parse_project_body(
        bullet_match.group("body")
    )
    if len(lines) > 1:
        description = " ".join([description, *(line.strip() for line in lines[1:])]).strip()
    canonical_project_url = canonicalize_public_url(project_url)
    project_id = create_project_id(project_url)
    raw_markdown = "\n".join(lines)
    source_record_id = stable_identifier(
        "record",
        snapshot.repository,
        source_file.source_path,
        developer.developer_id,
        canonical_project_url,
        collected_on.isoformat() if collected_on else "unknown-date",
        str(occurrence),
    )
    return SourceRecord(
        source_record_id=source_record_id,
        source_snapshot_id=snapshot.snapshot_id,
        source_revision=snapshot.revision,
        source_id=source_file.source_id,
        source_path=source_file.source_path,
        source_board=source_file.audience,
        archived_source=source_file.archived,
        line_start=line_start,
        line_end=line_start + len(lines) - 1,
        collected_on=collected_on,
        developer_id=developer.developer_id,
        developer_name=developer.name,
        developer_location=developer.location,
        developer_github_url=developer.github_url,
        developer_links=developer.links,
        project_id=project_id,
        project_name=project_name,
        project_url=project_url,
        canonical_project_url=canonical_project_url,
        project_status=STATUS_BY_TOKEN.get(
            bullet_match.group("status"),
            ProjectStatus.UNKNOWN,
        ),
        project_description=description,
        more_information_urls=more_information_urls,
        raw_markdown=raw_markdown,
    )


def _is_continuation(line: str) -> bool:
    if not line.strip():
        return False
    if line.startswith("#") or PROJECT_BULLET.match(line):
        return False
    return line.startswith(("  ", "\t"))


def _parse_source_file(
    *,
    snapshot: UpstreamSnapshot,
    snapshot_directory: Path,
    source_file: SourceFileSnapshot,
) -> tuple[list[SourceRecord], list[SourceParseIssue]]:
    content_path = snapshot_directory / source_file.storage_path
    lines = content_path.read_text(encoding="utf-8-sig").splitlines()
    records: list[SourceRecord] = []
    issues: list[SourceParseIssue] = []
    collected_on: date | None = None
    developer: DeveloperContext | None = None
    occurrence_by_identity: dict[tuple[str, str, date], int] = {}
    line_index = 0

    while line_index < len(lines):
        raw_line = lines[line_index]
        line_number = line_index + 1
        date_match = DATE_HEADING.match(raw_line)
        if date_match:
            try:
                collected_on = date(
                    int(date_match.group("year")),
                    int(date_match.group("month")),
                    int(date_match.group("day")),
                )
            except ValueError as error:
                issues.append(
                    _issue(
                        source_file=source_file,
                        line_number=line_number,
                        severity=IssueSeverity.ERROR,
                        code="invalid_collection_date",
                        message=str(error),
                        raw_markdown=raw_line,
                    )
                )
                collected_on = None
            developer = None
            line_index += 1
            continue

        if DEVELOPER_HEADING.match(raw_line):
            try:
                developer = _parse_developer_context(
                    source_id=source_file.source_id,
                    line_number=line_number,
                    raw_markdown=raw_line,
                )
            except ValueError as error:
                issues.append(
                    _issue(
                        source_file=source_file,
                        line_number=line_number,
                        severity=IssueSeverity.ERROR,
                        code="invalid_developer_heading",
                        message=str(error),
                        raw_markdown=raw_line,
                    )
                )
                developer = None
            else:
                for invalid_link in developer.invalid_links:
                    issues.append(
                        _issue(
                            source_file=source_file,
                            line_number=line_number,
                            severity=IssueSeverity.WARNING,
                            code="invalid_developer_link",
                            message=f"ignored invalid developer link: {invalid_link}",
                            raw_markdown=raw_line,
                        )
                    )
            line_index += 1
            continue

        if (
            source_file.archived
            and collected_on is not None
            and developer is None
            and raw_line.strip()
            and not raw_line.lstrip().startswith(("#", "-", "*"))
        ):
            next_nonblank = next(
                (candidate for candidate in lines[line_index + 1 :] if candidate.strip()),
                "",
            )
            if PROJECT_BULLET.match(next_nonblank):
                try:
                    developer = _parse_developer_context(
                        source_id=source_file.source_id,
                        line_number=line_number,
                        raw_markdown=f"#### {raw_line.strip()}",
                    )
                except ValueError:
                    pass
                else:
                    issues.append(
                        _issue(
                            source_file=source_file,
                            line_number=line_number,
                            severity=IssueSeverity.INFO,
                            code="legacy_developer_heading",
                            message=(
                                "parsed a legacy developer heading without Markdown heading marks"
                            ),
                            raw_markdown=raw_line,
                        )
                    )
                    line_index += 1
                    continue

        project_match = PROJECT_BULLET.match(raw_line)
        if not project_match:
            line_index += 1
            continue

        project_lines = [raw_line]
        continuation_index = line_index + 1
        while continuation_index < len(lines) and _is_continuation(lines[continuation_index]):
            project_lines.append(lines[continuation_index])
            continuation_index += 1

        if collected_on is None:
            issues.append(
                _issue(
                    source_file=source_file,
                    line_number=line_number,
                    severity=IssueSeverity.ERROR,
                    code="project_missing_context",
                    message="project entry has no active collection date context",
                    raw_markdown="\n".join(project_lines),
                )
            )
            line_index = continuation_index
            continue
        if developer is None:
            developer = DeveloperContext(
                line_number=line_number,
                name="Unknown developer",
                location=None,
                github_url=None,
                links=[],
                developer_id=stable_identifier(
                    "developer",
                    "unknown-developer-v1",
                    source_file.source_id,
                    collected_on.isoformat(),
                ),
                raw_markdown="",
                invalid_links=[],
            )
            issues.append(
                _issue(
                    source_file=source_file,
                    line_number=line_number,
                    severity=IssueSeverity.WARNING,
                    code="missing_developer_attribution",
                    message="project was retained with an explicit unknown developer",
                    raw_markdown="\n".join(project_lines),
                )
            )

        project_links = _find_project_links(project_match.group("body"))
        raw_project_url = project_links[0].url if project_links else ""
        try:
            repaired_project_url, _ = _coerce_public_url(raw_project_url)
            occurrence_key = (
                developer.developer_id,
                canonicalize_public_url(repaired_project_url),
                collected_on,
            )
            occurrence = occurrence_by_identity.get(occurrence_key, 0)
            occurrence_by_identity[occurrence_key] = occurrence + 1
            record = _record_from_lines(
                snapshot=snapshot,
                source_file=source_file,
                collected_on=collected_on,
                developer=developer,
                line_start=line_number,
                lines=project_lines,
                occurrence=occurrence,
            )
        except ValueError as error:
            missing_project_url = bool(project_links) and not raw_project_url.strip()
            issues.append(
                _issue(
                    source_file=source_file,
                    line_number=line_number,
                    severity=(
                        IssueSeverity.WARNING if missing_project_url else IssueSeverity.ERROR
                    ),
                    code=(
                        "missing_project_url" if missing_project_url else "invalid_project_entry"
                    ),
                    message=(
                        "project entry was not structured because the upstream project URL is empty"
                        if missing_project_url
                        else str(error)
                    ),
                    raw_markdown="\n".join(project_lines),
                )
            )
        else:
            records.append(record)
            if raw_project_url != record.project_url:
                issues.append(
                    _issue(
                        source_file=source_file,
                        line_number=line_number,
                        severity=IssueSeverity.WARNING,
                        code="inferred_url_scheme",
                        message=f"normalized malformed URL to {record.project_url}",
                        raw_markdown="\n".join(project_lines),
                    )
                )
            if not record.project_description:
                issues.append(
                    _issue(
                        source_file=source_file,
                        line_number=line_number,
                        severity=IssueSeverity.WARNING,
                        code="missing_project_description",
                        message="project was retained without an upstream description",
                        raw_markdown="\n".join(project_lines),
                    )
                )
            if record.project_status is ProjectStatus.UNKNOWN:
                issues.append(
                    _issue(
                        source_file=source_file,
                        line_number=line_number,
                        severity=IssueSeverity.WARNING,
                        code="unknown_project_status",
                        message=f"unrecognized status token: {project_match.group('status')}",
                        raw_markdown="\n".join(project_lines),
                    )
                )
        line_index = continuation_index
    return records, issues


def parse_upstream_snapshot(
    *,
    snapshot: UpstreamSnapshot,
    snapshots_root: Path,
) -> ParsedSourceSnapshot:
    snapshot_directory = snapshots_root / snapshot.snapshot_id
    records: list[SourceRecord] = []
    issues: list[SourceParseIssue] = []
    detected_project_entry_count = 0
    for source_file in snapshot.files:
        content_path = snapshot_directory / source_file.storage_path
        detected_project_entry_count += sum(
            bool(PROJECT_BULLET.match(line))
            for line in content_path.read_text(encoding="utf-8-sig").splitlines()
        )
        file_records, file_issues = _parse_source_file(
            snapshot=snapshot,
            snapshot_directory=snapshot_directory,
            source_file=source_file,
        )
        records.extend(file_records)
        issues.extend(file_issues)

    duplicate_groups: dict[str, list[SourceRecord]] = {}
    for record in records:
        duplicate_groups.setdefault(record.project_id, []).append(record)
    for project_records in duplicate_groups.values():
        developer_ids = {record.developer_id for record in project_records}
        project_names = {record.project_name.casefold() for record in project_records}
        if len(project_records) > 1 and (len(developer_ids) > 1 or len(project_names) > 1):
            representative = project_records[0]
            issues.append(
                _issue(
                    source_file=next(
                        source_file
                        for source_file in snapshot.files
                        if source_file.source_id == representative.source_id
                    ),
                    line_number=representative.line_start,
                    severity=IssueSeverity.WARNING,
                    code="duplicate_project_identity",
                    message=(
                        f"{len(project_records)} source records share a canonical project URL "
                        "but disagree on project or developer identity"
                    ),
                    raw_markdown=representative.raw_markdown,
                )
            )

    return ParsedSourceSnapshot(
        source_snapshot_id=snapshot.snapshot_id,
        source_revision=snapshot.revision,
        parsed_at=datetime.now(timezone.utc),
        detected_project_entry_count=detected_project_entry_count,
        unparsed_project_entry_count=detected_project_entry_count - len(records),
        records=records,
        issues=issues,
    )
