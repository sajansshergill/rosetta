
"""Daily schedule definitions (Dagster-compatible when installed)."""
from __future__ import annotations

DAILY_CRON = "0 6 * * *"  # 06:00 ET-ish local
SCHEDULE_NAME = "rosetta_daily_pipeline"
SCHEDULE_DESCRIPTION = "Generate, load bronze, build gold, run reconciliation"
