import gzip
import json
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, text

from app.backup import backup_filename, prune, run_backup


@pytest.fixture
def engine(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"))
        c.execute(text("INSERT INTO users (name) VALUES ('ali'), ('sara')"))
    return eng


def test_backup_contains_table_rows(engine, tmp_path):
    path = run_backup(engine, tmp_path / "b", now=datetime(2026, 11, 16, 2, 0, 0))
    with gzip.open(path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    assert [r["name"] for r in data["tables"]["users"]["rows"]] == ["ali", "sara"]


def test_filename_has_timestamp():
    assert backup_filename(datetime(2026, 11, 16, 2, 0, 5)) == "whowroteit_20261116_020005.json.gz"


def test_prune_keeps_newest(tmp_path):
    base = datetime(2026, 11, 1)
    for i in range(10):
        (tmp_path / backup_filename(base + timedelta(days=i))).write_text("x")
    assert len(prune(tmp_path, keep=7)) == 3
    assert len(list(tmp_path.glob("*.json.gz"))) == 7


def test_failure_leaves_no_file(tmp_path):
    bad = create_engine("sqlite:////nonexistent_folder/x.db")
    with pytest.raises(RuntimeError):
        run_backup(bad, tmp_path)
    assert list(tmp_path.glob("*")) == []