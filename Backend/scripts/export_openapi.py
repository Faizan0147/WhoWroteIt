"""Write the API contract to docs/api/openapi.json. Run from Backend/: python -m scripts.export_openapi"""
import json
import sys
from pathlib import Path

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "docs" / "api" / "openapi.json"


def render() -> str:
    from app.main import app

    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    CONTRACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT_PATH.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {CONTRACT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
