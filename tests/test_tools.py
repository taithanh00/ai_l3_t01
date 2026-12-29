"""Input đúng và sai, kiểm tra cả việc DB không đổi khi bị từ chối."""
import sqlite3
from contextlib import closing

import pytest

from app.tools import run_tool


def rows(path):
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute("SELECT * FROM issues ORDER BY id").fetchall()


# ---------- input đúng ----------

def test_search_open_p1_login():
    result, is_error = run_tool("search_issues", {"query": "đăng nhập", "status": "open", "priority": "P1"})
    assert not is_error
    assert [i["id"] for i in result["issues"]] == ["ISS-0001", "ISS-0002"]


@pytest.mark.parametrize("query", ["ĐĂNG NHẬP", "  đăng nhập  "])
def test_search_ignores_vietnamese_case_and_spaces(query):
    assert run_tool("search_issues", {"query": query})[0]["total"] == 5


def test_search_matches_decomposed_unicode():
    import unicodedata
    query = unicodedata.normalize("NFD", "đăng nhập")
    assert run_tool("search_issues", {"query": query})[0]["total"] == 5


def test_search_limit_reports_total():
    result, _ = run_tool("search_issues", {"limit": 3})
    assert (result["total"], result["returned"]) == (12, 3)


def test_get_issue():
    result, is_error = run_tool("get_issue", {"issue_id": "ISS-0005"})
    assert not is_error and result["issue"]["priority"] == "P0"


def test_update_status(temp_db):
    result, is_error = run_tool("update_issue_status", {"issue_id": "ISS-0001", "new_status": "in_progress"})
    assert not is_error and result["old_status"] == "open"
    assert run_tool("get_issue", {"issue_id": "ISS-0001"})[0]["issue"]["status"] == "in_progress"


# ---------- input sai ----------

@pytest.mark.parametrize(
    "tool, arguments, field",
    [
        ("search_issues", {"priority": "cao"}, "priority"),
        ("search_issues", {"priority": "p1"}, "priority"),
        ("search_issues", {"status": "done"}, "status"),
        ("search_issues", {"limit": 0}, "limit"),
        ("search_issues", {"limit": 51}, "limit"),
        ("search_issues", {"limit": "5"}, "limit"),
        ("search_issues", {"query": "a"}, "query"),
        ("search_issues", {"query": "   "}, "query"),
        ("search_issues", {"query": "x" * 101}, "query"),
        ("search_issues", {"query": 123}, "query"),
        ("search_issues", {"severity": "P1"}, "severity"),
        ("get_issue", {}, "issue_id"),
        ("get_issue", None, "issue_id"),
        ("get_issue", {"issue_id": 1}, "issue_id"),
        ("get_issue", {"issue_id": "1"}, "issue_id"),
        ("get_issue", {"issue_id": "ISS-00001"}, "issue_id"),
        ("get_issue", {"issue_id": "ISS-0001\n"}, "issue_id"),
        ("get_issue", {"issue_id": "ISS-١٢٣٤"}, "issue_id"),
        ("get_issue", {"issue_id": "ISS-0001' OR '1'='1"}, "issue_id"),
        ("update_issue_status", {"issue_id": "ISS-0001"}, "new_status"),
        ("update_issue_status", {"issue_id": "ISS-0001", "new_status": "xong"}, "new_status"),
        ("update_issue_status", {"issue_id": "ISS-0001", "new_status": "closed", "force": True}, "force"),
    ],
)
def test_invalid_argument(temp_db, tool, arguments, field):
    before = rows(temp_db)
    result, is_error = run_tool(tool, arguments)
    assert is_error and result["code"] == "INVALID_ARGUMENT"
    assert field in [e["field"] for e in result["errors"]]
    assert result["hint"]
    assert rows(temp_db) == before


def test_enum_error_lists_allowed_values():
    result, _ = run_tool("search_issues", {"priority": "cao"})
    assert result["errors"][0]["allowed"] == ["P0", "P1", "P2", "P3"]


def test_invalid_input_never_opens_db(monkeypatch):
    from app import db
    monkeypatch.setattr(db, "connect", lambda: pytest.fail("đã chạm vào SQLite"))
    assert run_tool("search_issues", {"priority": "cao"})[1]


def test_sql_injection_in_query_is_plain_text(temp_db):
    before = rows(temp_db)
    result, is_error = run_tool("search_issues", {"query": "'; DROP TABLE issues; --"})
    assert not is_error and result["total"] == 0
    assert rows(temp_db) == before


@pytest.mark.parametrize("wildcard", ["%%", "__"])
def test_like_wildcards_are_literal(wildcard):
    assert run_tool("search_issues", {"query": wildcard})[0]["total"] == 0


@pytest.mark.parametrize("tool, extra", [("get_issue", {}), ("update_issue_status", {"new_status": "closed"})])
def test_not_found(tool, extra):
    result, is_error = run_tool(tool, {"issue_id": "ISS-9999", **extra})
    assert is_error and result["code"] == "NOT_FOUND"


@pytest.mark.parametrize("issue_id, new_status", [("ISS-0004", "in_progress"), ("ISS-0001", "open")])
def test_invalid_transition(temp_db, issue_id, new_status):
    before = rows(temp_db)
    result, is_error = run_tool("update_issue_status", {"issue_id": issue_id, "new_status": new_status})
    assert is_error and result["code"] == "INVALID_TRANSITION" and result["allowed"]
    assert rows(temp_db) == before


def test_unknown_tool():
    result, is_error = run_tool("delete_everything", {})
    assert is_error and result["code"] == "UNKNOWN_TOOL"


def test_internal_error_hides_details(tmp_path, monkeypatch):
    monkeypatch.setenv("ISSUES_DB", str(tmp_path / "khong-co.db"))
    result, is_error = run_tool("search_issues", {})
    assert is_error and result["code"] == "INTERNAL_ERROR"
    text = str(result)
    assert "Traceback" not in text and "sqlite" not in text.lower() and "khong-co" not in text
    assert not (tmp_path / "khong-co.db").exists()
