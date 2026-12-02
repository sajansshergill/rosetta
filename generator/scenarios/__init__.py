"""Hand-built business scenarios with known answers. Each scenario owns its stores so
golden tests can isolate it inside a shared dataset.

Every module exposes:
  NAME         scenario id (matches tests/fixtures/<name>.json when a fixture exists)
  STORES       store_ids the scenario writes to (no other scenario uses them)
  DESCRIPTION  one line
  build(world) append the scenario's rows
"""
from generator.scenarios import (
    cross_channel_return,
    duplicate_pos_event,
    exchange,
    jacket_return,
    late_refund,
    partial_return,
)

SCENARIOS = {
    m.NAME: m
    for m in (jacket_return, exchange, partial_return, cross_channel_return, late_refund, duplicate_pos_event)
}


def build_all(world) -> list[str]:
    for module in SCENARIOS.values():
        module.build(world)
    return list(SCENARIOS)