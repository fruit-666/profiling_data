import re
from io import BytesIO
from typing import Dict, List, Optional
from urllib.parse import urlparse

import pandas as pd


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]*$")


def _identifier(value: str, label: str) -> str:
    if not IDENTIFIER.fullmatch(value):
        raise ValueError(f"invalid {label}")
    return value


def _records(frame: pd.DataFrame) -> Dict[str, object]:
    frame = frame.where(pd.notna(frame), None)
    return {
        "columns": [str(column) for column in frame.columns],
        "rows": frame.astype(object).values.tolist(),
    }


def read_excel(content: bytes, sheet_name: Optional[str], limit: int) -> Dict[str, object]:
    frame = pd.read_excel(
        BytesIO(content),
        sheet_name=sheet_name if sheet_name else 0,
        nrows=limit,
    )
    return _records(frame)


def read_mysql(
    host: str,
    port: int,
    username: str,
    password: str,
    database: str,
    table: str,
    limit: int,
) -> Dict[str, object]:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import URL

    database = _identifier(database, "database")
    table = _identifier(table, "table")
    url = URL.create(
        "mysql+pymysql",
        username=username,
        password=password,
        host=host,
        port=port,
        database=database,
    )
    engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 10})
    try:
        with engine.connect() as connection:
            frame = pd.read_sql(text(f"SELECT * FROM `{table}` LIMIT :limit"), connection, params={"limit": limit})
    finally:
        engine.dispose()
    return _records(frame)


def read_clickhouse(
    host: str,
    port: int,
    username: str,
    password: str,
    database: str,
    table: str,
    secure: bool,
    limit: int,
) -> Dict[str, object]:
    import clickhouse_connect

    database = _identifier(database, "database")
    table = _identifier(table, "table")
    client = clickhouse_connect.get_client(
        host=host,
        port=port,
        username=username,
        password=password,
        database=database,
        secure=secure,
        connect_timeout=10,
    )
    try:
        result = client.query(f"SELECT * FROM `{database}`.`{table}` LIMIT {limit}")
        frame = pd.DataFrame(result.result_rows, columns=result.column_names)
    finally:
        client.close()
    return _records(frame)


def read_elasticsearch(
    url: str,
    index: str,
    username: Optional[str],
    password: Optional[str],
    api_key: Optional[str],
    verify_certs: bool,
    query: Dict[str, object],
    limit: int,
) -> Dict[str, object]:
    from elasticsearch import Elasticsearch

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
        raise ValueError("invalid Elasticsearch URL")
    if not re.fullmatch(r"[A-Za-z0-9._*,-]+", index):
        raise ValueError("invalid index")

    options: Dict[str, object] = {
        "verify_certs": verify_certs,
        "request_timeout": 15,
    }
    if api_key:
        options["api_key"] = api_key
    elif username:
        options["basic_auth"] = (username, password or "")
    client = Elasticsearch(url, **options)
    try:
        response = client.search(index=index, query=query or {"match_all": {}}, size=limit)
        documents: List[Dict[str, object]] = [hit.get("_source", {}) for hit in response["hits"]["hits"]]
        frame = pd.json_normalize(documents)
    finally:
        client.close()
    return _records(frame)