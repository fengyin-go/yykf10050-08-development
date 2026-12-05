"""领域共用的等级归一、时间和证据处理工具。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

GRADE_ORDER = ("高", "中", "低")
GRADE_LABELS = {"高": "高风险", "中": "中风险", "低": "低风险"}


def now_iso() -> str:
    """返回带时区的秒级 ISO 时间，用于流转留痕。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def normalize_grade(value: Any) -> str | None:
    """把“高风险 / 高级 / 中”等写法归一为 高、中、低；无法识别时返回 None。"""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    for grade in GRADE_ORDER:
        if grade in text:
            return grade
    return None


def grade_label(value: Any) -> str:
    grade = normalize_grade(value)
    return GRADE_LABELS.get(grade or "", str(value or "—"))


def as_evidence_list(value: Any) -> list[Any]:
    """兼容字符串、字符串列表和结构化证据列表。"""
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [item for item in value if item not in (None, "")]
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    return [value]
