from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple


DIMENSIONS: Tuple[str, ...] = ("完整性", "有效性", "一致性", "唯一性", "及时性")


@dataclass(frozen=True)
class QualityRules:
    required: Sequence[str] = field(default_factory=tuple)
    unique: Sequence[str] = field(default_factory=tuple)
    score_column: Optional[str] = None
    score_range: Tuple[float, float] = (0, 100)
    phone_column: Optional[str] = None
    date_column: Optional[str] = None
    updated_column: Optional[str] = None
    fresh_days: int = 30
    department_column: Optional[str] = None
    departments: Sequence[str] = field(default_factory=tuple)
    base_date: date = field(default_factory=date.today)
    weights: Dict[str, float] = field(
        default_factory=lambda: {
            "完整性": 25,
            "有效性": 30,
            "一致性": 20,
            "唯一性": 15,
            "及时性": 10,
        }
    )


@dataclass(frozen=True)
class QualityIssue:
    row: int
    column: str
    value: object
    dimension: str
    rule: str
    reason: str
    action: str
    repair_level: str
    severity: str


@dataclass(frozen=True)
class QualityReport:
    issues: List[QualityIssue]
    scores: Dict[str, int]
    total_score: int

    @property
    def affected_rows(self) -> int:
        return len({issue.row for issue in self.issues})