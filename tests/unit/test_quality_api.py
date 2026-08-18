from fastapi.testclient import TestClient
from unittest.mock import patch

from quality_app.api import app


client = TestClient(app)


def test_analyze_returns_frontend_contract() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "columns": ["报名ID", "姓名", "考试成绩"],
            "rows": [["BM001", "", "105"], ["BM001", "李娜", "88"]],
            "rules": {
                "required": ["姓名"],
                "unique": ["报名ID"],
                "score_column": "考试成绩",
                "base_date": "2026-08-09",
            },
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"] == {"issue_count": 2, "hit_count": 3, "auto_count": 0}
    assert payload["scores"]["总分"] == 65
    assert {issue["type"] for issue in payload["issues"]} == {
        "必填为空",
        "超出上限",
        "唯一键重复",
    }
    assert all(issue["status"] == "待处理" for issue in payload["issues"])


def test_analyze_rejects_unknown_columns() -> None:
    response = client.post(
        "/api/analyze",
        json={
            "columns": ["姓名"],
            "rows": [["张伟"]],
            "rules": {"required": ["不存在"]},
        },
    )

    assert response.status_code == 422
    assert "missing columns: 不存在" in response.json()["detail"]


def test_mysql_source_returns_common_data_contract() -> None:
    with patch(
        "quality_app.api.sources.read_mysql",
        return_value={"columns": ["id", "name"], "rows": [[1, "张伟"]]},
    ):
        response = client.post(
            "/api/sources/mysql",
            json={
                "host": "db.example.test",
                "port": 3306,
                "username": "reader",
                "password": "secret",
                "database": "quality",
                "table": "students",
                "limit": 100,
            },
        )

    assert response.status_code == 200
    assert response.json() == {"columns": ["id", "name"], "rows": [[1, "张伟"]]}


def test_source_error_does_not_expose_credentials() -> None:
    with patch(
        "quality_app.api.sources.read_mysql",
        side_effect=RuntimeError("connection mysql://reader:secret@db failed"),
    ):
        response = client.post(
            "/api/sources/mysql",
            json={
                "host": "db.example.test",
                "port": 3306,
                "username": "reader",
                "password": "secret",
                "database": "quality",
                "table": "students",
            },
        )

    assert response.status_code == 422
    assert "secret" not in response.text
