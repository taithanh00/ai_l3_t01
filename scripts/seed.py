"""Tạo lại DB với dữ liệu mẫu (giả). Chạy: python scripts/seed.py"""
import sys
from contextlib import closing
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.db import SCHEMA, db_path  # noqa: E402

# (tiêu đề, mô tả, trạng thái, ưu tiên, người xử lý)
ISSUES = [
    ("Đăng nhập Google trả lỗi 500", "Người dùng bấm đăng nhập bằng Google thì gặp lỗi 500.", "open", "P1", "an"),
    ("Không đăng nhập được sau khi đổi mật khẩu", "Phiên cũ không bị hủy, form đăng nhập báo sai mật khẩu.", "open", "P1", "binh"),
    ("Trang đăng nhập chậm trên di động", "Mất hơn 8 giây mới hiện form.", "open", "P2", None),
    ("Đăng nhập SSO bị vòng lặp chuyển hướng", "Đã sửa cấu hình callback.", "closed", "P1", "an"),
    ("Cổng thanh toán từ chối mọi giao dịch", "Toàn bộ khách không thanh toán được.", "in_progress", "P0", "chi"),
    ("Xuất báo cáo CSV sai dấu tiếng Việt", "Mở bằng Excel bị lỗi font.", "open", "P2", "dung"),
    ("Email thông báo gửi hai lần", "Job gửi mail chạy trùng.", "in_progress", "P2", "binh"),
    ("Sai chính tả ở trang trợ giúp", "Mục câu hỏi thường gặp.", "open", "P3", None),
    ("Mất dữ liệu nháp khi hết phiên", "Người dùng bị đẩy về trang đăng nhập và mất nội dung đang soạn.", "in_progress", "P1", "chi"),
    ("Nút tải lên không phản hồi", "Chỉ xảy ra trên Safari.", "closed", "P2", "dung"),
    ("Biểu đồ dashboard lệch múi giờ", "Số liệu lệch một ngày.", "open", "P2", "an"),
    ("Thêm chế độ tối", "Yêu cầu tính năng.", "closed", "P3", None),
]


def seed(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("DROP TABLE IF EXISTS issues")
        conn.execute(SCHEMA)
        conn.executemany(
            "INSERT INTO issues VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (f"ISS-{n:04d}", title, desc, status, priority, who,
                 f"2026-12-{n:02d}T09:00:00+00:00", f"2026-12-{n:02d}T09:00:00+00:00")
                for n, (title, desc, status, priority, who) in enumerate(ISSUES, start=1)
            ],
        )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định không in được tiếng Việt
    seed(db_path())
    print(f"Đã tạo {len(ISSUES)} issue trong {db_path()}")
