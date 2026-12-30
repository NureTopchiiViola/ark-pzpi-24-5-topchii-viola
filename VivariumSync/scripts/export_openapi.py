"""Експорт машинозчитуваної специфікації OpenAPI 3.1 у файл openapi.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from Task2.VivariumSync.app.main import app

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head", "trace"}


def main() -> None:
    schema = app.openapi()
    output_path = ROOT_DIR / "openapi.json"
    output_path.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    paths = schema.get("paths", {})
    operations = sum(
        1
        for path_item in paths.values()
        for method in path_item
        if method.lower() in HTTP_METHODS
    )
    print(f"Exported {output_path.name}: {len(paths)} paths, {operations} operations.")


if __name__ == "__main__":
    main()