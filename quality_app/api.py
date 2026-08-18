import logging
import os
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, validator

from ydata_profiling.quality import QualityRules, analyze_quality

from quality_app import sources


logger = logging.getLogger("quality_app")

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT.parent / "examples" / "htmls" / "数据治理智能体_用户体验优化版.html"

# Limits guard against oversized payloads causing memory/CPU exhaustion.
MAX_ROWS = int(os.environ.get("QUALITY_APP_MAX_ROWS", "20000"))
MAX_COLUMNS = int(os.environ.get("QUALITY_APP_MAX_COLUMNS", "200"))
MAX_SOURCE_ROWS = int(os.environ.get("QUALITY_APP_MAX_SOURCE_ROWS", "20000"))
MAX_UPLOAD_BYTES = int(os.environ.get("QUALITY_APP_MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("QUALITY_APP_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]


class AnalyzeRules(BaseModel):
    required: List[str] = Field(default_factory=list)
    unique: List[str] = Field(default_factory=list)
    score_column: Optional[str] = None
    score_range: Tuple[float, float] = (0, 100)
    phone_column: Optional[str] = None
    date_column: Optional[str] = None
    updated_column: Optional[str] = None
    fresh_days: int = 30
    department_column: Optional[str] = None
    departments: List[str] = Field(default_factory=list)
    base_date: date = Field(default_factory=date.today)
    weights: Dict[str, float] = Field(
        default_factory=lambda: {
            "完整性": 25,
            "有效性": 30,
            "一致性": 20,
            "唯一性": 15,
            "及时性": 10,
        }
    )

    @validator("fresh_days")
    def fresh_days_must_be_non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("must be non-negative")
        return value


class AnalyzeRequest(BaseModel):
    columns: List[str]
    rows: List[List[object]]
    rules: AnalyzeRules

    @validator("columns")
    def columns_must_be_unique(cls, value: List[str]) -> List[str]:
        if not value:
            raise ValueError("at least one column is required")
        if len(value) > MAX_COLUMNS:
            raise ValueError(f"too many columns (max {MAX_COLUMNS})")
        if len(value) != len(set(value)):
            raise ValueError("column names must be unique")
        return value


class DatabaseSourceRequest(BaseModel):
    host: str
    port: int = Field(gt=0, le=65535)
    username: str
    password: str = ""
    database: str
    table: str
    secure: bool = False
    limit: int = Field(default=1000, gt=0, le=MAX_SOURCE_ROWS)


class ElasticsearchSourceRequest(BaseModel):
    url: str
    index: str
    username: Optional[str] = None
    password: Optional[str] = None
    api_key: Optional[str] = None
    verify_certs: bool = True
    query: Dict[str, object] = Field(default_factory=lambda: {"match_all": {}})
    limit: int = Field(default=1000, gt=0, le=MAX_SOURCE_ROWS)


def _source_error(source_name: str, error: Exception) -> HTTPException:
    logger.warning("%s source connection failed: %s", source_name, type(error).__name__)
    return HTTPException(status_code=422, detail=f"无法读取 {source_name} 数据，请检查连接参数和读取权限")

    @validator("rows")
    def rows_must_match_columns(
        cls, value: List[List[object]], values: Dict[str, object]
    ) -> List[List[object]]:
        if len(value) > MAX_ROWS:
            raise ValueError(f"too many rows (max {MAX_ROWS})")
        width = len(values.get("columns", []))
        if any(len(row) != width for row in value):
            raise ValueError("every row must match the number of columns")
        return value


def _rules_from_request(data: AnalyzeRules) -> QualityRules:
    return QualityRules(
        required=tuple(data.required),
        unique=tuple(data.unique),
        score_column=data.score_column,
        score_range=data.score_range,
        phone_column=data.phone_column,
        date_column=data.date_column,
        updated_column=data.updated_column,
        fresh_days=data.fresh_days,
        department_column=data.department_column,
        departments=tuple(data.departments),
        base_date=data.base_date,
        weights=data.weights,
    )


def create_app() -> FastAPI:
    app = FastAPI(title="数据治理智能体 API", version="0.1.0")

    if ALLOWED_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=ALLOWED_ORIGINS,
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
        )

    @app.get("/api/health")
    def health() -> Dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/analyze")
    def analyze(request: AnalyzeRequest) -> Dict[str, object]:
        frame = pd.DataFrame(request.rows, columns=request.columns)
        try:
            report = analyze_quality(frame, _rules_from_request(request.rules))
        except ValueError as error:
            logger.warning("analyze_quality rejected request: %s", error)
            raise HTTPException(status_code=422, detail="invalid analysis request") from error
        except Exception as error:  # noqa: BLE001 - guard against unexpected failures
            logger.exception("analyze_quality failed unexpectedly")
            raise HTTPException(status_code=500, detail="internal server error") from error

        issues = [
            {
                "id": index,
                "row": issue.row,
                "col": issue.column,
                "value": "" if pd.isna(issue.value) else issue.value,
                "dim": issue.dimension,
                "type": issue.rule,
                "reason": issue.reason,
                "action": issue.action,
                "level": issue.repair_level,
                "sev": issue.severity,
                "status": "待处理",
            }
            for index, issue in enumerate(report.issues)
        ]
        return {
            "issues": issues,
            "scores": {**report.scores, "总分": report.total_score},
            "summary": {
                "issue_count": report.affected_rows,
                "hit_count": len(report.issues),
                "auto_count": sum(issue.repair_level == "自动" for issue in report.issues),
            },
        }

    @app.post("/api/sources/excel")
    async def source_excel(
        file: UploadFile = File(...),
        sheet_name: Optional[str] = Form(default=None),
        limit: int = Form(default=1000, gt=0, le=MAX_SOURCE_ROWS),
    ) -> Dict[str, object]:
        if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
            raise HTTPException(status_code=422, detail="仅支持 .xlsx 或 .xls 文件")
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Excel 文件超过上传大小限制")
        try:
            return sources.read_excel(content, sheet_name, limit)
        except Exception as error:
            raise _source_error("Excel", error) from error

    @app.post("/api/sources/mysql")
    def source_mysql(request: DatabaseSourceRequest) -> Dict[str, object]:
        try:
            return sources.read_mysql(
                request.host, request.port, request.username, request.password,
                request.database, request.table, request.limit,
            )
        except Exception as error:
            raise _source_error("MySQL", error) from error

    @app.post("/api/sources/clickhouse")
    def source_clickhouse(request: DatabaseSourceRequest) -> Dict[str, object]:
        try:
            return sources.read_clickhouse(
                request.host, request.port, request.username, request.password,
                request.database, request.table, request.secure, request.limit,
            )
        except Exception as error:
            raise _source_error("ClickHouse", error) from error

    @app.post("/api/sources/elasticsearch")
    def source_elasticsearch(request: ElasticsearchSourceRequest) -> Dict[str, object]:
        try:
            return sources.read_elasticsearch(
                request.url, request.index, request.username, request.password,
                request.api_key, request.verify_certs, request.query, request.limit,
            )
        except Exception as error:
            raise _source_error("Elasticsearch", error) from error

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(FRONTEND)

    return app


app = create_app()
