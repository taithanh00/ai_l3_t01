"""Định nghĩa tool và luồng: validate -> thực thi -> kết quả hoặc lỗi có cấu trúc."""
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from pydantic import ValidationError

from app import db
from app.errors import ToolError, invalid_argument
from app.models import GetIssueInput, SearchIssuesInput, ToolInput, UpdateIssueStatusInput

log = logging.getLogger("issues")

TRANSITIONS = {
    "open": ["in_progress", "closed"],
    "in_progress": ["open", "closed"],
    "closed": ["open"],
}


def _require(issue_id: str) -> dict:
    issue = db.get(issue_id)
    if issue is None:
        raise ToolError(
            "NOT_FOUND",
            f"Không có issue {issue_id}.",
            "Không đoán mã khác. Dùng search_issues để tìm mã đúng, hoặc báo cho người dùng.",
        )
    return issue


def search_issues(args: SearchIssuesInput) -> dict:
    total, issues = db.search(args.query, args.status, args.priority, args.limit)
    return {"total": total, "returned": len(issues), "issues": issues}


def get_issue(args: GetIssueInput) -> dict:
    return {"issue": _require(args.issue_id)}


def update_issue_status(args: UpdateIssueStatusInput) -> dict:
    old = _require(args.issue_id)["status"]
    allowed = TRANSITIONS[old]
    if args.new_status not in allowed:
        raise ToolError(
            "INVALID_TRANSITION",
            f"Không chuyển được {args.issue_id} từ '{old}' sang '{args.new_status}'.",
            "Chọn một trạng thái trong 'allowed', hoặc hỏi lại người dùng.",
            current_status=old,
            allowed=allowed,
        )
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if not db.set_status(args.issue_id, old, args.new_status, now):
        raise ToolError("CONFLICT", "Issue vừa bị thay đổi.", "Gọi get_issue để xem trạng thái mới.")
    return {"issue_id": args.issue_id, "old_status": old, "new_status": args.new_status}


@dataclass(frozen=True)
class ToolSpec:
    description: str
    model: type[ToolInput]
    handler: Callable
    read_only: bool


TOOLS = {
    "search_issues": ToolSpec(
        "Tìm issue theo cụm từ, trạng thái, mức ưu tiên. Chỉ đọc. "
        "Dùng khi chưa biết mã issue. Mức ưu tiên là P0 (khẩn cấp nhất) đến P3, "
        "không dùng từ như 'cao' hay 'thấp'.",
        SearchIssuesInput,
        search_issues,
        read_only=True,
    ),
    "get_issue": ToolSpec(
        "Xem chi tiết một issue theo mã ISS-0000. Chỉ đọc.",
        GetIssueInput,
        get_issue,
        read_only=True,
    ),
    "update_issue_status": ToolSpec(
        "Đổi trạng thái một issue (GHI vào DB). Chỉ gọi khi người dùng yêu cầu đổi. "
        "Chuyển hợp lệ: open->in_progress|closed, in_progress->open|closed, closed->open.",
        UpdateIssueStatusInput,
        update_issue_status,
        read_only=False,
    ),
}


def run_tool(name: str, arguments: dict | None) -> tuple[dict, bool]:
    """Trả về (payload, is_error). Không ném exception ra ngoài."""
    try:
        spec = TOOLS.get(name)
        if spec is None:
            raise ToolError("UNKNOWN_TOOL", f"Không có tool '{name[:80]}'.", "Dùng một tool trong 'allowed'.",
                            allowed=list(TOOLS))
        try:
            args = spec.model.model_validate(arguments or {})
        except ValidationError as exc:
            raise invalid_argument(exc, spec.model.model_json_schema()) from None
        return spec.handler(args), False
    except ToolError as exc:
        return exc.payload, True
    except Exception:
        log.exception("Lỗi nội bộ khi chạy tool %r", name)  # chỉ nằm ở log server
        return {
            "code": "INTERNAL_ERROR",
            "message": "Server gặp lỗi nội bộ.",
            "hint": "Không thử lại liên tục. Báo cho người dùng kiểm tra log server.",
        }, True
