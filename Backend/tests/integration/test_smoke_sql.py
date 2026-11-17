"""Runs docs/design/smoke_test.sql unchanged against the migrated database. SR-08, SR-28, SR-31.

The script inserts fixtures, expects every invalid row to be rejected, checks the cascades and the seed
config rows, and rolls everything back. Any FAIL raises an exception that stops it.
"""
from pathlib import Path

from sqlalchemy import Engine

SMOKE_SQL = Path(__file__).resolve().parents[3] / "docs" / "design" / "smoke_test.sql"
EXPECTED_PASSES = 16  # 14 rejected statements + cascade check + seed config check


def test_design_smoke_test_passes_on_migrated_schema(engine: Engine):
    notices: list[str] = []
    raw = engine.raw_connection()
    pg = raw.driver_connection
    try:
        pg.autocommit = True  # the script runs its own BEGIN ... ROLLBACK
        pg.add_notice_handler(lambda d: notices.append(d.message_primary or ""))
        pg.execute(SMOKE_SQL.read_text(encoding="utf-8"))
    finally:
        pg.autocommit = False  # the connection goes back to the pool; later tests need transactions
        raw.close()

    passes = [n for n in notices if n.startswith("PASS")]
    assert len(passes) == EXPECTED_PASSES, "\n".join(notices)
    assert not [n for n in notices if n.startswith("FAIL")]
