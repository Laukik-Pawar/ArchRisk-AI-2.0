import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from repository_scan import collect, parse_url

def test_url():
    assert parse_url("https://github.com/owner/repo.git") == ("owner", "repo")
    for url in ("file:///tmp/repo", "https://github.com/owner/repo/tree/main",
                "https://example.com/owner/repo", "https://github.com/owner/.."):
        with pytest.raises(ValueError):
            parse_url(url)

def test_collection(tmp_path):
    (tmp_path / "README.md").write_text("Frontend calls checkout.", encoding="utf-8")
    (tmp_path / "compose.yaml").write_text("services: {}", encoding="utf-8")
    (tmp_path / ".env").write_text("PRIVATE_VALUE", encoding="utf-8")
    (tmp_path / "app.py").write_text("password = 'PRIVATE_VALUE'\ncall()", encoding="utf-8")
    doc, manifest = collect(tmp_path)
    assert "PRIVATE_VALUE" not in doc
    assert "Frontend calls checkout." in doc
    assert doc.index("compose.yaml") < doc.index("README.md")
    assert len(manifest["included"]) == 3

def test_budget(tmp_path):
    (tmp_path / "README.md").write_text("x" * 5000, encoding="utf-8")
    doc, manifest = collect(tmp_path, budget=1000, per_file=200)
    assert len(doc) <= 1000
    assert manifest["included"][0]["truncated"]
