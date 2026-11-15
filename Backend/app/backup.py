#Daily database backup without pg_dump
import gzip
import json
import os
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from dotenv import dotenv_values
from sqlalchemy import create_engine, inspect, text

BASE_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = BASE_DIR / "backups"
KEEP = 7


def load_database_url() -> str:
    url = os.environ.get("DATABASE_URL") or dotenv_values(BASE_DIR / ".env").get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def backup_filename(now: datetime) -> str:
    return f"whowroteit_{now:%Y%m%d_%H%M%S}.json.gz"


def _json_default(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (Decimal, UUID)):
        return str(value)
    if isinstance(value, (bytes, memoryview)):
        return bytes(value).hex()
    return str(value)


def dump_database(engine) -> dict:
    #Read every table: {table: {"columns": [...], "rows": [...]}}
    data = {}
    with engine.connect() as conn:
        for name in sorted(inspect(engine).get_table_names()):
            result = conn.execute(text(f'SELECT * FROM "{name}"'))
            data[name] = {"columns": list(result.keys()),
                          "rows": [dict(r) for r in result.mappings()]}
    return data


def prune(backup_dir: Path, keep: int = KEEP) -> list:
    files = sorted(backup_dir.glob("whowroteit_*.json.gz"))
    old = files[:-keep] if keep > 0 else files
    for f in old:
        f.unlink()
    return old


def run_backup(engine, backup_dir: Path = BACKUP_DIR, keep: int = KEEP, now=None) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now()
    path = backup_dir / backup_filename(now)
    tmp = path.with_suffix(".tmp")
    try:
        payload = {"created_at": now.isoformat(), "tables": dump_database(engine)}
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            json.dump(payload, f, default=_json_default)
        tmp.replace(path)                      # a half-written file never becomes a backup
    except Exception as e:
        if tmp.exists():
            tmp.unlink()
        raise RuntimeError(f"backup failed: {type(e).__name__}") from e
    prune(backup_dir, keep)
    return path


def main() -> int:
    try:
        path = run_backup(create_engine(load_database_url()))
    except RuntimeError as e:
        print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] BACKUP FAILED: {e}", file=sys.stderr)
        return 1
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] Backup OK: {path.name} "
          f"({path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())