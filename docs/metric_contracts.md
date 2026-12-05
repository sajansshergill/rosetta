
# Metric contracts

Every Rosetta metric is a versioned YAML file in `/metrics` with:

- `name`, `version`, `owner`
- `description`, `grain`, `date_field`
- `sql_model` pointing at a dbt/metrics mart
- `tests` golden fixtures

Compile into the dbt semantic stub:

```bash
python -m metrics.compile_contracts
```

Contracts are the only definitions the AI assistant is allowed to cite.
