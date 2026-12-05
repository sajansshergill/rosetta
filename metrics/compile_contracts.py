
"""Compile YAML metric contracts into dbt metrics stub + fixture index.

Usage: python -m metrics.compile_contracts
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_compiled_semantic.yml"


def main() -> None:
    contracts = []
    for path in sorted(ROOT.glob("*.yml")):
        data = yaml.safe_load(path.read_text())
        if data and "name" in data:
            contracts.append(data)

    semantic = {
        "version": 2,
        "description": "Compiled from metrics/*.yml — source of truth for the assistant",
        "metrics": [
            {
                "name": c["name"],
                "label": c["name"],
                "description": c["description"],
                "owner": c["owner"],
                "version": c["version"],
                "sql_model": c["sql_model"],
            }
            for c in contracts
        ],
    }
    OUT.write_text(yaml.dump(semantic, sort_keys=False))
    index = {c["name"]: {"version": c["version"], "tests": c.get("tests", [])} for c in contracts}
    (ROOT / "_compiled_index.json").write_text(json.dumps(index, indent=2))
    print(f"Compiled {len(contracts)} contracts -> {OUT}")


if __name__ == "__main__":
    main()
