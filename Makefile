.PHONY: generate cdc bronze gold reconcile pipeline dashboard test eval lessons contracts dbt-build

generate:
	python -m generator.generate --scale 0.3

cdc:
	python -m ingestion.cdc_simulator

bronze:
	python -m ingestion.load_bronze

gold:
	python -m orchestration.build_gold

reconcile:
	python -m reconciliation.run_reconciliation

pipeline: generate cdc bronze gold reconcile

dashboard:
	streamlit run dashboard/app.py

test:
	pytest -q

eval:
	python -m evals.run_evals

lessons:
	python -m lessons.run all

contracts:
	python -m metrics.compile_contracts

dbt-build:
	cd dbt && dbt deps && dbt seed --profiles-dir . && dbt build --profiles-dir .
