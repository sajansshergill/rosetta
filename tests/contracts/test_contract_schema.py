from __future__ import annotations

import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "metrics" / "contract_schema.json").read_text())


def test_every_contract_has_required_fields():
    required = SCHEMA["required"]
    for path in (ROOT / "metrics").glob("*.yml"):
        if path.name.startswith("_"):
            continue
        data = yaml.safe_load(path.read_text())
        for key in required:
            assert key in data, f"{path.name} missing {key}"
        assert data["name"] == path.stem
