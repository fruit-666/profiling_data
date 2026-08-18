from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from ydata_profiling.quality.models import (
    DIMENSIONS,
    QualityIssue,
    QualityReport,
    QualityRules,
)


def _text(value: object) -> str:
    return "" if pd.isna(value) else str(value)


def _iso_date(value: object) -> Optional[datetime]:
    text = _text(value).strip()
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None
    return parsed if parsed.strftime("%Y-%m-%d") == text else None


def _score(passed: int, checked: int) -> int:
    return round(passed / checked * 100) if checked else 100


def _validate_rules(frame: pd.DataFrame, rules: QualityRules) -> None:
    configured = list(rules.required) + list(rules.unique)
    configured += [
        column
        for column in (
            rules.score_column,
            rules.phone_column,
            rules.date_column,
            rules.updated_column,
            rules.department_column,
        )
        if column
    ]
    missing = sorted(set(configured) - set(frame.columns))
    if missing:
        raise ValueError("Quality rules reference missing columns: " + ", ".join(missing))
    if rules.score_range[0] > rules.score_range[1]:
        raise ValueError("score_range minimum must not exceed maximum")
    if rules.fresh_days < 0:
        raise ValueError("fresh_days must be non-negative")
    if set(rules.weights) != set(DIMENSIONS) or sum(rules.weights.values()) <= 0:
        raise ValueError("weights must contain all five dimensions and have a positive sum")


def analyze_quality(frame: pd.DataFrame, rules: QualityRules) -> QualityReport:
    """Evaluate a pandas DataFrame against explicit five-dimension quality rules."""
    _validate_rules(frame, rules)
    issues: List[QualityIssue] = []

    def add(row: int, column: str, value: object, details: Tuple[str, ...]) -> None:
        issues.append(QualityIssue(row, column, value, *details))

    score_checked = score_failed = phone_checked = phone_failed = 0
    date_checked = date_invalid = date_consistency_failed = 0
    department_checked = department_failed = 0
    freshness_checked = freshness_failed = 0

    for position, (_, record) in enumerate(frame.iterrows(), start=2):
        for column in rules.required:
            if not _text(record[column]).strip():
                add(position, column, record[column], ("完整性", "必填为空", "必填字段留空", "联系数据提供者补齐", "人工", "高"))

        if rules.score_column and _text(record[rules.score_column]).strip():
            column, value = rules.score_column, record[rules.score_column]
            score_checked += 1
            try:
                number = float(value)
            except (TypeError, ValueError):
                score_failed += 1
                add(position, column, value, ("有效性", "类型错误", "应为数字", "换算成分数或退回重填", "人工", "高"))
            else:
                minimum, maximum = rules.score_range
                if number < minimum or number > maximum:
                    score_failed += 1
                    rule = "低于下限" if number < minimum else "超出上限"
                    add(position, column, value, ("有效性", rule, "超出允许范围", "核对原始成绩后修改", "人工", "阻断"))

        if rules.phone_column and _text(record[rules.phone_column]).strip():
            column, value = rules.phone_column, record[rules.phone_column]
            phone_checked += 1
            if not (_text(value).isdigit() and len(_text(value)) == 11 and _text(value).startswith("1")):
                phone_failed += 1
                add(position, column, value, ("有效性", "格式错误", "手机号应为11位数字", "联系本人核实", "人工", "高"))

        if rules.date_column and _text(record[rules.date_column]).strip():
            column, value = rules.date_column, record[rules.date_column]
            text, parsed = _text(value).strip(), _iso_date(value)
            date_checked += 1
            if parsed is None:
                date_consistency_failed += 1
                try:
                    slash_date = datetime.strptime(text, "%Y/%m/%d")
                except ValueError:
                    slash_date = None
                if slash_date:
                    add(position, column, value, ("一致性", "日期格式可解析", "日期写法不统一", "统一为 YYYY-MM-DD", "自动", "低"))
                elif "月" in text and text.endswith("日"):
                    add(position, column, value, ("一致性", "日期缺年份", "缺少年份", "确认年份后修复", "确认后", "中"))
                else:
                    date_invalid += 1
                    add(position, column, value, ("有效性", "非法日期", "不是真实存在的日期", "人工核实正确日期", "人工", "高"))

        if rules.department_column and _text(record[rules.department_column]).strip():
            column, value = rules.department_column, record[rules.department_column]
            text = _text(value)
            department_checked += 1
            if text != text.strip():
                department_failed += 1
                add(position, column, value, ("一致性", "多余空格", "首尾有空格", "自动去除空格", "自动", "低"))
            elif text not in rules.departments:
                department_failed += 1
                add(position, column, value, ("一致性", "非标准值", "不在标准部门字典", "确认后映射到标准部门", "确认后", "中"))

        if rules.updated_column:
            updated = _iso_date(record[rules.updated_column])
            if updated:
                freshness_checked += 1
                if (rules.base_date - updated.date()).days > rules.fresh_days:
                    freshness_failed += 1
                    add(position, rules.updated_column, record[rules.updated_column], ("及时性", "超期未更新", "超过允许更新期限", "核实同步任务或归档属性", "人工", "中"))

    duplicate_count = 0
    if rules.unique:
        seen: Dict[Tuple[str, ...], int] = {}
        for position, (_, record) in enumerate(frame.iterrows(), start=2):
            key = tuple(_text(record[column]) for column in rules.unique)
            if not any(part.strip() for part in key):
                continue
            if key in seen:
                duplicate_count += 1
                add(position, "+".join(rules.unique), " | ".join(key), ("唯一性", "唯一键重复", "与第 {} 行重复".format(seen[key]), "确认后删除多余行", "确认后", "高"))
            else:
                seen[key] = position

    required_cells = len(frame) * len(rules.required)
    missing_count = sum(issue.dimension == "完整性" for issue in issues)
    validity_checked = score_checked + phone_checked + date_checked
    validity_failed = score_failed + phone_failed + date_invalid
    consistency_checked = date_checked + department_checked
    consistency_failed = date_consistency_failed + department_failed
    scores = {
        "完整性": _score(required_cells - missing_count, required_cells),
        "有效性": _score(validity_checked - validity_failed, validity_checked),
        "一致性": _score(consistency_checked - consistency_failed, consistency_checked),
        "唯一性": _score(len(frame) - duplicate_count, len(frame)),
        "及时性": _score(freshness_checked - freshness_failed, freshness_checked),
    }
    weight_total = sum(rules.weights.values())
    total_score = round(sum(scores[name] * rules.weights[name] for name in DIMENSIONS) / weight_total)
    return QualityReport(issues=issues, scores=scores, total_score=total_score)