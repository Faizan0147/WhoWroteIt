"""Write the API contract to docs/api/openapi.json. Run from Backend/: python -m scripts.export_openapi"""
import json
import os
import sys
from pathlib import Path

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "docs" / "api" / "openapi.json"


def render() -> str:
    # Building the spec needs no database or real secret; placeholders let it run on any machine
    os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://user:password@localhost:5432/unused")
    os.environ.setdefault("JWT_SECRET", "placeholder-only-used-to-build-the-openapi-spec")
    from app.main import app

    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    CONTRACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT_PATH.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {CONTRACT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
