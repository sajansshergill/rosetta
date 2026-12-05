"""Shared fixtures: scenario-only world and a temp DuckDB with gold built."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

from generator.entities import MessConfig, World
from generator.generate import build_world, load_config
from generator.sources.gl import build_gl
from ingestion.cdc_simulator import write_events
from ingestion.load_bronze import load
from orchestration.build_gold import build as build_gold
from reconciliation.run_reconciliation import main as reconcile_main


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def scenario_world():
    cfg = load_config()
    world, as_of = build_world(cfg, scenarios_only=True)
    build_gl(world, as_of=as_of)
    return world


@pytest.fixture
def scenario_raw(tmp_path, scenario_world):
    out = tmp_path / "raw"
    scenario_world.write(out)
    write_events(out)
    return out


@pytest.fixture
def scenario_db(tmp_path, scenario_raw, monkeypatch):
    db = tmp_path / "test.duckdb"
    monkeypatch.setenv("DUCKDB_PATH", str(db))
    load(scenario_raw, db)
    build_gold(db)
    return db
