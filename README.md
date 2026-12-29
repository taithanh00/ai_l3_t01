# T01: Tool schemas cho issue tracker (MCP + SQLite)

Model chỉ đề xuất tool và tham số. Server validate rồi mới chạm vào SQLite.

## Chạy

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\seed.py        # 12 issue mẫu (dữ liệu giả)
.venv\Scripts\python -m pytest -q
```

Cấu hình cho MCP client (thay `C:\\duong-dan\\t01`):

```json
{
  "mcpServers": {
    "issues": {
      "command": "C:\\duong-dan\\t01\\.venv\\Scripts\\python.exe",
      "args": ["-m", "app.server"],
      "env": { "PYTHONPATH": "C:\\duong-dan\\t01" }
    }
  }
}
```

Biến tùy chọn: `ISSUES_DB` (đường dẫn DB), `ISSUES_CALL_LOG` (ghi mỗi lần gọi thành một dòng JSON).

## Code

| Phần | File |
|---|---|
| Schema đầu vào (Pydantic, sinh ra JSON Schema) | [app/models.py](app/models.py) |
| Mô tả tool, luồng validate rồi thực thi | [app/tools.py](app/tools.py) |
| Đổi lỗi validate thành lỗi model sửa được | [app/errors.py](app/errors.py) |
| Truy vấn SQLite có tham số | [app/db.py](app/db.py) |
| MCP server (stdio) | [app/server.py](app/server.py) |
| Unit test input đúng/sai, test qua stdio | [tests/](tests/) |

## Tool

| Tool | Tham số | Ràng buộc |
|---|---|---|
| `search_issues` | `query`, `status`, `priority`, `limit` (tùy chọn) | query 2–100 ký tự; status `open`/`in_progress`/`closed`; priority `P0`–`P3`; limit 1–50 |
| `get_issue` | `issue_id` | bắt buộc, `^ISS-[0-9]{4}$` |
| `update_issue_status` | `issue_id`, `new_status` | bắt buộc; `open`→`in_progress`/`closed`, `in_progress`→`open`/`closed`, `closed`→`open` |

Mọi tool từ chối trường lạ (`additionalProperties: false`) và không tự ép kiểu (`"5"` không thành `5`).

Lỗi trả về với `isError: true`, gồm `code`, `message`, `hint` và chi tiết để sửa. Các mã:
`INVALID_ARGUMENT`, `NOT_FOUND`, `INVALID_TRANSITION`, `CONFLICT`, `UNKNOWN_TOOL`, `INTERNAL_ERROR`.
Stack trace chỉ ghi ở stderr của server.

## Log chạy thật

Client: Claude Code (`claude -p`), tắt hết tool có sẵn, chỉ nối server này.
Tạo lại bằng `python scripts/run_client_demo.py`.

| File | Nội dung |
|---|---|
| [evidence/1-success.log](evidence/1-success.log) | Gọi thành công: tìm issue P1 đang mở về đăng nhập |
| [evidence/2-self-correct.log](evidence/2-self-correct.log) | `priority="cao"` bị `isError`, model tự sửa sang `P0`, `P1` |
| [evidence/3-stop.log](evidence/3-stop.log) | `ISS-9999` bị `NOT_FOUND`, model dừng và hỏi lại |
| [evidence/server-calls.jsonl](evidence/server-calls.jsonl) | Cùng các lần gọi, ghi từ phía server |

Ca 2 được cố ý tạo ra: prompt yêu cầu gửi nguyên văn `priority="cao"`, vì schema đã có enum nên
bình thường model tự đổi sang `P0`/`P1`. Các file `.log` đã lược phần thông tin máy của client.

## Chưa thuộc T01

Phân quyền allow/ask/deny, bảng `audit_log`, che secret và `delete_issue` thuộc T03.
Hiện `update_issue_status` ghi thẳng vào DB, không hỏi xác nhận ở phía server.
Resource và Prompt thuộc T02.
