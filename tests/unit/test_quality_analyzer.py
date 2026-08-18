from datetime import date

import pandas as pd
import pytest

from ydata_profiling.quality import QualityRules, analyze_quality


def test_analyze_quality_reproduces_prototype_dimensions() -> None:
    frame = pd.DataFrame(
        [
            ["BM001", "张伟", "13800138001", "研发部", "2026-08-01", "88", "2026-08-08"],
            ["BM002", "", "138", "研发中心", "2026/8/3", "105", "2024-05-01"],
            ["BM002", "李娜", "13900139002", "市场部 ", "2026-13-45", "优秀", "2026-08-08"],
        ],
        columns=["报名ID", "姓名", "手机号", "部门", "报名日期", "考试成绩", "更新时间"],
    )
    rules = QualityRules(
        required=("姓名", "手机号"),
        unique=("报名ID",),
        score_column="考试成绩",
        phone_column="手机号",
        date_column="报名日期",
        updated_column="更新时间",
        department_column="部门",
        departments=("研发部", "市场部"),
        base_date=date(2026, 8, 9),
    )

    report = analyze_quality(frame, rules)

    assert {issue.dimension for issue in report.issues} == {"完整性", "有效性", "一致性", "唯一性", "及时性"}
    assert {issue.rule for issue in report.issues} >= {
        "必填为空",
        "格式错误",
        "超出上限",
        "类型错误",
        "日期格式可解析",
        "非法日期",
        "非标准值",
        "多余空格",
        "唯一键重复",
        "超期未更新",
    }
    assert report.scores == {"完整性": 83, "有效性": 56, "一致性": 33, "唯一性": 67, "及时性": 67}
    assert report.total_score == 61
    assert report.affected_rows == 2


def test_analyze_quality_rejects_unknown_rule_columns() -> None:
    with pytest.raises(ValueError, match="missing columns: 不存在"):
        analyze_quality(pd.DataFrame({"姓名": ["张伟"]}), QualityRules(required=("不存在",)))