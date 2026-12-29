import pytest

from scripts.seed import seed


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Mỗi test dùng một DB riêng, không đụng data/issues.db."""
    path = tmp_path / "issues.db"
    seed(path)
    monkeypatch.setenv("ISSUES_DB", str(path))
    monkeypatch.delenv("ISSUES_CALL_LOG", raising=False)
    return path
