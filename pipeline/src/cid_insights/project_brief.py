from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

LEGACY_PROJECT_BRIEF_SECTION_TITLES = (
    "一句话说明",
    "它解决什么问题",
    "谁会使用它",
    "产品如何解决问题",
    "核心能力",
    "与现有方式相比的差异",
    "值得独立开发者借鉴的地方",
    "限制与未知信息",
    "事实与推断",
    "公开来源",
)

PROJECT_BRIEF_SECTION_TITLES = (
    "一句话说明",
    "它解决什么问题",
    "业务视角",
    "谁会使用它",
    "产品如何解决问题",
    "核心能力",
    "技术视角",
    "与现有方式相比的差异",
    "值得独立开发者借鉴的地方",
    "限制与未知信息",
    "事实与推断",
    "公开来源",
)

_TITLE_PATTERN = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_SECTION_PATTERN = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
_WHITESPACE_PATTERN = re.compile(r"\s+")


@dataclass(frozen=True)
class ProjectBrief:
    """A tolerant parse of the human-readable project analysis artifact."""

    title: str | None
    section_titles: tuple[str, ...]
    sections: dict[str, str]

    def section(self, title: str) -> str:
        return self.sections.get(title, "")


def normalize_brief_text(value: str) -> str:
    return _WHITESPACE_PATTERN.sub(" ", value).strip()


def first_paragraph(value: str) -> str:
    paragraphs = re.split(r"\r?\n\s*\r?\n", value.strip(), maxsplit=1)
    return paragraphs[0].strip() if paragraphs else ""


def parse_project_brief(path: Path) -> ProjectBrief:
    content = path.read_text(encoding="utf-8")
    title_match = _TITLE_PATTERN.search(content)
    section_matches = list(_SECTION_PATTERN.finditer(content))
    sections: dict[str, str] = {}

    for index, section_match in enumerate(section_matches):
        section_end = (
            section_matches[index + 1].start() if index + 1 < len(section_matches) else len(content)
        )
        sections[section_match.group(1).strip()] = content[
            section_match.end() : section_end
        ].strip()

    return ProjectBrief(
        title=title_match.group(1).strip() if title_match else None,
        section_titles=tuple(match.group(1).strip() for match in section_matches),
        sections=sections,
    )


def expected_project_brief_section_titles(schema_version: str) -> tuple[str, ...]:
    if schema_version == "2.2":
        return PROJECT_BRIEF_SECTION_TITLES
    return LEGACY_PROJECT_BRIEF_SECTION_TITLES


def follows_one_sentence_contract(value: str) -> bool:
    normalized_value = normalize_brief_text(value)
    if "面向" in normalized_value and "通过" in normalized_value:
        return True

    english_value = normalized_value.casefold()
    has_audience = bool(re.search(r"\bfor\b", english_value))
    has_mechanism = bool(re.search(r"\b(?:through|using|by)\b", english_value))
    return has_audience and has_mechanism
