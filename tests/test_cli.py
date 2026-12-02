"""Explicit initialization and a loopback-only launcher without access logs."""

import sys

import pytest

from shortener import cli
from shortener.database import Database


def test_launcher_initializes_owned_storage_and_uses_loopback(monkeypatch, tmp_path):
    path = tmp_path / "synthetic-links.sqlite3"
    monkeypatch.setattr(
        sys, "argv", ["url-shortener", "init-db", "--database", str(path)]
    )
    assert cli.main() == 0
    with Database(path).connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM links").fetchone()[0] == 0
    captured = {}
    monkeypatch.setattr(
        cli.uvicorn, "run", lambda app, **options: captured.update(options)
    )
    monkeypatch.setattr(
        sys, "argv", ["url-shortener", "serve", "--database", str(path)]
    )
    assert cli.main() == 0
    assert captured["host"] == "127.0.0.1" and captured["port"] == 8014
    assert captured["access_log"] is False


def test_version_and_missing_database_error_are_safe(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(sys, "argv", ["url-shortener", "--version"])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 0
    assert capsys.readouterr().out.strip() == "url-shortener 1.0.0"
    path = tmp_path / "synthetic-private-missing.sqlite3"
    monkeypatch.setattr(
        sys, "argv", ["url-shortener", "serve", "--database", str(path)]
    )
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 2
    assert str(path) not in capsys.readouterr().err
    assert not path.exists()
