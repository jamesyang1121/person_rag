"""MySQL connection and API access log persistence."""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from app.config import (
    API_LOG_ENABLED,
    MYSQL_DATABASE,
    MYSQL_HOST,
    MYSQL_PASSWORD,
    MYSQL_PORT,
    MYSQL_USER,
)

logger = logging.getLogger(__name__)

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS api_access_log (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    client_ip VARCHAR(45) NOT NULL COMMENT '访问 IP',
    method VARCHAR(10) NOT NULL COMMENT 'HTTP 方法',
    path VARCHAR(512) NOT NULL COMMENT '接口路径',
    query_string TEXT COMMENT '查询参数',
    request_body MEDIUMTEXT COMMENT '请求体/入参',
    response_status INT COMMENT 'HTTP 状态码',
    response_body MEDIUMTEXT COMMENT '响应体/出参',
    duration_ms INT COMMENT '耗时(毫秒)',
    user_agent VARCHAR(512) COMMENT 'User-Agent',
    error_message TEXT COMMENT '异常信息',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '访问时间',
    INDEX idx_created_at (created_at),
    INDEX idx_path (path(191)),
    INDEX idx_client_ip (client_ip)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='API 接口访问日志';
"""


def _connect_kwargs() -> dict[str, Any]:
    return {
        "host": MYSQL_HOST,
        "port": MYSQL_PORT,
        "user": MYSQL_USER,
        "password": MYSQL_PASSWORD,
        "database": MYSQL_DATABASE,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "connect_timeout": 10,
        "read_timeout": 30,
        "write_timeout": 30,
        "autocommit": True,
    }


@contextmanager
def get_connection():
    conn = pymysql.connect(**_connect_kwargs())
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Connect to MySQL and ensure api_access_log table exists."""
    if not API_LOG_ENABLED:
        logger.info("API 访问日志已关闭 (API_LOG_ENABLED=false)")
        return

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(_CREATE_TABLE_SQL)
    logger.info(
        "MySQL 已连接，日志表 api_access_log 就绪 (%s:%s/%s)",
        MYSQL_HOST,
        MYSQL_PORT,
        MYSQL_DATABASE,
    )


def insert_api_log(
    *,
    client_ip: str,
    method: str,
    path: str,
    query_string: str | None,
    request_body: str | None,
    response_status: int | None,
    response_body: str | None,
    duration_ms: int,
    user_agent: str | None,
    error_message: str | None = None,
    created_at: datetime | None = None,
) -> None:
    if not API_LOG_ENABLED:
        return

    sql = """
        INSERT INTO api_access_log (
            client_ip, method, path, query_string, request_body,
            response_status, response_body, duration_ms, user_agent,
            error_message, created_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    params = (
        client_ip,
        method,
        path,
        query_string or None,
        request_body,
        response_status,
        response_body,
        duration_ms,
        (user_agent or "")[:512] or None,
        error_message,
        created_at or datetime.now(),
    )

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)


def ping_db() -> dict[str, Any]:
    """Health check helper."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            row = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS cnt FROM api_access_log")
            count_row = cur.fetchone()
    return {
        "ok": bool(row and row.get("ok") == 1),
        "host": MYSQL_HOST,
        "database": MYSQL_DATABASE,
        "log_rows": count_row.get("cnt", 0) if count_row else 0,
    }


def summarize_json(text: str | None) -> str | None:
    """Pretty-print JSON strings for log storage."""
    if not text:
        return text
    stripped = text.strip()
    if not stripped:
        return text
    try:
        return json.dumps(json.loads(stripped), ensure_ascii=False, indent=2)
    except (json.JSONDecodeError, TypeError):
        return text
