
"""Dagster Definitions entrypoint.

If dagster is not installed, `python -m orchestration.definitions` runs the local pipeline.
"""
from __future__ import annotations

import sys

from orchestration.assets import run_pipeline
from orchestration.schedules import DAILY_CRON, SCHEDULE_NAME
from orchestration.sensors import should_trigger


def build_dagster_defs():
    from dagster import Definitions, RunRequest, ScheduleDefinition, SensorDefinition, asset, define_asset_job

    @asset
    def synthetic_sources():
        from orchestration.assets import asset_generate
        return str(asset_generate())

    @asset(deps=[synthetic_sources])
    def cdc_events():
        from orchestration.assets import asset_cdc
        return asset_cdc()

    @asset(deps=[cdc_events])
    def bronze_tables():
        from orchestration.assets import asset_bronze
        return asset_bronze()

    @asset(deps=[bronze_tables])
    def gold_metrics():
        from orchestration.assets import asset_gold
        return asset_gold()

    @asset(deps=[gold_metrics])
    def reconciliation_breaks():
        from orchestration.assets import asset_reconcile
        asset_reconcile()
        return "ok"

    job = define_asset_job("rosetta_pipeline", selection="*")
    schedule = ScheduleDefinition(job=job, cron_schedule=DAILY_CRON, name=SCHEDULE_NAME)

    def _sensor(_context):
        if should_trigger():
            yield RunRequest(run_key=None, job_name="rosetta_pipeline")

    sensor = SensorDefinition(name="raw_files_sensor", evaluation_fn=_sensor, job=job)
    return Definitions(assets=[synthetic_sources, cdc_events, bronze_tables, gold_metrics, reconciliation_breaks],
                       schedules=[schedule], sensors=[sensor], jobs=[job])


try:
    defs = build_dagster_defs()
except ImportError:
    defs = None


if __name__ == "__main__":
    if "--dagster" in sys.argv and defs is not None:
        print("Dagster Definitions loaded:", SCHEDULE_NAME)
    else:
        run_pipeline()
