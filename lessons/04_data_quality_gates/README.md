# 04 · Data quality gates

> **Say it in an interview (30 sec):** "I validate every incoming batch against an expectation suite
> before it's allowed downstream. Each expectation has a severity: critical failures quarantine the
> file so silver never sees it; warnings load but get logged. For fields that are legitimately
> sometimes empty I use a `mostly` threshold instead of all-or-nothing. That's the difference
> between catching bad data early and explaining a wrong number to the CFO."

## Why this matters

Bad data that reaches a dashboard is 10× more expensive than bad data stopped at the door: someone
makes a decision on it, then you have to find it, fix it, backfill, and explain. This is also the
QA mindset applied to data, which is your strongest story as a former SDET.

## The theory

An **expectation** is a testable statement about data: "order_id is never null", "account is one
of these four values", "refund_amount is between 0.01 and 10,000". Great Expectations (GX),
Soda, dbt tests and Deequ all formalize this.

| Expectation | Catches |
|---|---|
| columns match set | schema drift: a renamed or dropped column |
| not null | missing keys |
| unique | duplicate primary keys |
| in set | unknown codes (a new channel nobody told you about) |
| regex | malformed formats (dates, SKUs, emails) |
| between | impossible values (negative quantity, $1M t-shirt) |
| row count between | empty or truncated files |

**Severity** decides the action:
- `critical` → **quarantine**: move the file aside with a report; nothing downstream changes.
- `warning` → load it, log it, alert someone.

**`mostly`**: the share of rows that must pass. `customer_id` not null with `mostly: 0.7` says
"up to 30% anonymous walk-in sales is normal; more than that means something broke".

**Where gates live:** at ingestion (stop bad files), in transformation (dbt tests on models), and
on outputs (reconciliation). Rosetta has all three.

## How Rosetta uses it

- `great_expectations/expectations/*.json`: the suites, in GX format, with `meta.severity`.
- `great_expectations/checkpoints/bronze_to_silver_gate.yml`: which suite applies to which table.
- `ingestion/quarantine.py`: the validator and `quarantine_file()`.
- `ingestion/load_bronze.py`: calls the gate before every load.
- `tests/ingestion/test_quarantine.py`: corrupts an account code and asserts it never reaches bronze.

## Your exercise

Open `exercise/gate.py`: implement the five checks, `validate()` and `route()`.

## Gotchas

- Treat empty strings as null when data arrives as CSV/strings.
- `unique` should ignore nulls (two missing values aren't a duplicate key).
- Don't make everything critical. A gate that quarantines every day gets turned off.
- Quarantine must be *visible*: log it, alert, and show it on a dashboard (Rosetta's Data Quality page).

## Interview questions

**Q: How do you handle bad data in a pipeline?**
A: Classify it. Critical problems (schema change, null keys, unknown codes) quarantine the batch
with a report and an alert. Non-critical problems load with a warning. Row-level issues get
flagged in staging. And every check is code-reviewed and versioned like any other code.

**Q: What's the difference between a dbt test and a Great Expectations check?**
A: Mostly *where* they run. GX-style checks validate raw files before load; dbt tests validate
models after transformation. Use both: one protects the warehouse, the other protects your logic.

**Q: How do you avoid alert fatigue?**
A: Severity levels, `mostly` thresholds for naturally sparse fields, and tune noisy checks
instead of ignoring them.

**Q: A source adds a new column. What happens?**
A: The column-set expectation fails, the file is quarantined, and someone decides whether to
accept the new schema, which is a deliberate change instead of a silent one.