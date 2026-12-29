"""Schema đầu vào của từng tool. JSON Schema gửi cho model được sinh từ chính các model này."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Status = Literal["open", "in_progress", "closed"]
Priority = Literal["P0", "P1", "P2", "P3"]

# Dùng [0-9] thay cho \d vì \d nhận cả chữ số Unicode (ví dụ "١").
IssueId = Annotated[
    str,
    StringConstraints(pattern=r"^ISS-[0-9]{4}$"),
    Field(description="Mã issue, dạng ISS-0001 (ISS- và đúng 4 chữ số)."),
]


class ToolInput(BaseModel):
    # extra="forbid": từ chối trường model tự bịa. strict=True: không tự ép "5" thành 5.
    model_config = ConfigDict(extra="forbid", strict=True)


class SearchIssuesInput(ToolInput):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)] | None = Field(
        None, description="Cụm từ cần tìm trong tiêu đề hoặc mô tả, ví dụ 'đăng nhập'."
    )
    status: Status | None = Field(None, description="Lọc theo trạng thái.")
    priority: Priority | None = Field(
        None, description="Lọc theo mức ưu tiên: P0 (khẩn cấp nhất) đến P3 (thấp nhất)."
    )
    limit: int = Field(10, ge=1, le=50, description="Số issue tối đa trả về.")


class GetIssueInput(ToolInput):
    issue_id: IssueId


class UpdateIssueStatusInput(ToolInput):
    issue_id: IssueId
    new_status: Status = Field(description="Trạng thái mới.")
