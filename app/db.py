"""Truy cập SQLite. Mọi giá trị từ ngoài vào đều đi qua tham số '?'."""
import os
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "issues.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS issues (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('open', 'in_progress', 'closed')),
    priority    TEXT NOT NULL CHECK (priority IN ('P0', 'P1', 'P2', 'P3')),
    assignee    TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
"""


def db_path() -> Path:
    return Path(os.environ.get("ISSUES_DB") or DEFAULT_DB)


def _fold(text: str) -> str:
    # LIKE của SQLite chỉ bỏ qua hoa/thường với ASCII, nên "Đăng" không khớp "đăng".
    return unicodedata.normalize("NFC", text).casefold()


def connect() -> closing:
    # mode=rw: thiếu file DB thì báo lỗi, không âm thầm tạo DB rỗng.
    conn = sqlite3.connect(f"{db_path().resolve().as_uri()}?mode=rw", uri=True)
    conn.row_factory = sqlite3.Row
    conn.create_function("fold", 1, _fold, deterministic=True)
    return closing(conn)


def search(query: str | None, status: str | None, priority: str | None, limit: int) -> tuple[int, list[dict]]:
    where = """
        WHERE (:status IS NULL OR status = :status)
          AND (:priority IS NULL OR priority = :priority)
          AND (:query IS NULL OR instr(fold(title || ' ' || description), fold(:query)) > 0)
    """
    params = {"query": query, "status": status, "priority": priority, "limit": limit}
    with connect() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM issues {where}", params).fetchone()[0]
        rows = conn.execute(
            "SELECT id, title, status, priority, assignee FROM issues "
            f"{where} ORDER BY priority, id LIMIT :limit",
            params,
        ).fetchall()
    return total, [dict(r) for r in rows]


def get(issue_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()
    return dict(row) if row else None


def set_status(issue_id: str, old_status: str, new_status: str, now: str) -> bool:
    """Chỉ cập nhật khi trạng thái vẫn là old_status. Trả về False nếu đã bị đổi trước đó."""
    with connect() as conn, conn:
        cur = conn.execute(
            "UPDATE issues SET status = ?, updated_at = ? WHERE id = ? AND status = ?",
            (new_status, now, issue_id, old_status),
        )
    return cur.rowcount == 1
