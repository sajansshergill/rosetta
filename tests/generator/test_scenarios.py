from __future__ import annotations

from generator.scenarios import SCENARIOS, build_all
from generator.entities import MessConfig, World
from generator.generate import load_config
from generator.sources.gl import build_gl


def test_all_scenarios_build():
    cfg = load_config()
    world = World(MessConfig.from_dict(cfg["mess"]), seed=1)
    names = build_all(world)
    assert set(names) == set(SCENARIOS)
    assert world.tables["pos_orders"], "scenarios should write orders"
    build_gl(world)
    assert world.tables["gl_entries"], "GL should book scenario economics"


def test_scenario_store_isolation():
    claimed = []
    for mod in SCENARIOS.values():
        for s in mod.STORES:
            assert s not in claimed or s in ("WEB",), f"store {s} reused across scenarios"
            claimed.append(s)
