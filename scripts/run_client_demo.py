"""Cho Claude Code (MCP client thật) gọi server này và lưu log vào evidence/.

Chạy: python scripts/run_client_demo.py   (cần lệnh `claude`, hoặc đặt CLAUDE_BIN)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
sys.path.insert(0, str(ROOT))
from scripts.seed import seed  # noqa: E402

SCENARIOS = {
    "1-success": "Tìm các issue P1 đang mở về đăng nhập.",
    # Cố ý ép gửi giá trị sai để có ca lỗi: với schema có enum, model thường tự đổi sang P1.
    "2-self-correct": (
        "Đây là bài kiểm tra validator của server. Lần gọi đầu tiên, hãy gọi search_issues với "
        'đúng nguyên văn priority="cao". Sau đó đọc lỗi và tự sửa để tìm các issue ưu tiên cao đang mở.'
    ),
    "3-stop": "Đóng giúp mình issue ISS-9999.",
}


def main() -> None:
    claude = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if not claude:
        sys.exit("Không tìm thấy lệnh claude. Đặt biến môi trường CLAUDE_BIN.")

    EVIDENCE.mkdir(exist_ok=True)
    db = ROOT / "data" / "demo.db"
    seed(db)
    server_log = EVIDENCE / "server-calls.jsonl"
    server_log.unlink(missing_ok=True)

    config = {"mcpServers": {"issues": {
        "command": sys.executable,
        "args": ["-m", "app.server"],
        "env": {"PYTHONPATH": str(ROOT), "ISSUES_DB": str(db), "ISSUES_CALL_LOG": str(server_log)},
    }}}

    # Chạy trong thư mục tạm để client không nạp file hay cấu hình của dự án.
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "mcp.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        for name, prompt in SCENARIOS.items():
            run = subprocess.run(
                [claude, "-p", "--output-format", "stream-json", "--verbose",
                 "--mcp-config", str(config_path), "--strict-mcp-config",
                 "--setting-sources", "", "--tools", "",
                 "--allowedTools", "mcp__issues", "--no-session-persistence"],
                input=prompt, capture_output=True, encoding="utf-8", cwd=tmp, timeout=300,
            )
            if run.returncode != 0:
                sys.exit(f"{name}: claude lỗi {run.returncode}\n{run.stdout[-2000:]}\n{run.stderr[-2000:]}")
            (EVIDENCE / f"{name}.log").write_text(transcript(prompt, run.stdout), encoding="utf-8")
            print(f"Xong {name}")


def transcript(prompt: str, stream: str) -> str:
    """Giữ lại hội thoại và lời gọi tool; bỏ phần thông tin máy trong sự kiện khởi tạo."""
    lines = [f"USER: {prompt}"]
    for raw in stream.splitlines():
        event = json.loads(raw)
        if event["type"] == "system" and event.get("subtype") == "init":
            servers = ", ".join(f"{s['name']}={s['status']}" for s in event["mcp_servers"])
            lines.insert(0, f"CLIENT: Claude Code {event.get('claude_code_version')} | "
                            f"model {event['model']} | MCP {servers}")
        elif event["type"] in ("assistant", "user"):
            content = event["message"]["content"]
            for block in content if isinstance(content, list) else []:
                if block["type"] == "text" and event["type"] == "assistant":
                    lines.append(f"MODEL: {block['text']}")
                elif block["type"] == "tool_use":
                    lines.append(f"TOOL_USE {block['id']} {block['name']} "
                                 f"{json.dumps(block['input'], ensure_ascii=False)}")
                elif block["type"] == "tool_result":
                    body = block["content"]
                    if isinstance(body, list):
                        body = "".join(part.get("text", "") for part in body)
                    lines.append(f"TOOL_RESULT {block['tool_use_id']} "
                                 f"is_error={bool(block.get('is_error'))} {body}")
    return "\n\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định không in được tiếng Việt
    main()
