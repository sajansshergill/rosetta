# 01 · Python data modeling & deterministic test data

> **Say it in an interview (30 sec):** "I model records as dataclasses so the shape is explicit and
> typed, and I generate test data with a *seeded* random generator so every run produces the exact
> same dataset. That makes tests reproducible: if a number changes, it's because the code changed,
> not because the data did."

## Why this matters

Every pipeline needs test data. Real production data is private, huge and changes daily, so you
can't write a test that says "net sales must be $100" against it. A synthetic generator gives you
data with **known answers**. But only if it is deterministic.

## The theory

**Dataclasses.** `@dataclass` turns a class into a typed record: it writes `__init__`, `__repr__`
and `__eq__` for you. `frozen=True` makes instances immutable (and hashable), which is what you
want for master data like a product: nobody should change a product's price halfway through a run.

```python
@dataclass(frozen=True)
class Product:
    product_id: str
    unit_price: float
```

A `@property` computes a value from other fields on demand, so it can never be out of sync:

```python
@property
def amount(self) -> float:
    return round(self.unit_price * self.quantity, 2)
```

**Seeded randomness.** `random.random()` uses one *global* generator shared by your whole program.
If any library also calls it, your sequence changes. Instead, create your own:

```python
rng = random.Random(42)   # its own state, seeded
rng.random()              # same sequence every run with seed 42
```

Same seed → same output. Different seed → different but equally reproducible output. Never touch
the global generator in library code.

**Readable, sortable IDs.** `ORD-0000001` sorts correctly as text (zero-padded) and tells you the
entity type at a glance. One counter *per prefix* keeps orders and refunds numbered independently.

## How Rosetta uses it

- `generator/entities.py`: `Product`, `Store`, `OrderLine`, `Order` dataclasses; `IdFactory`;
  `World` holds a `random.Random(seed)` that every source writer shares.
- `generator/config.yml`: `seed: 42`. Change it and you get a different but reproducible world.
- `tests/generator/test_scenarios.py::test_build_all_is_deterministic` proves two builds match.

## Your exercise

Open `exercise/models.py` and fill in the three TODOs:

1. `OrderLine.amount`: price × quantity, rounded to cents
2. `IdFactory.next(prefix)`: `ORD-0000001`, `ORD-0000002`… with a separate counter per prefix
3. `generate_orders(n, seed)`: build `n` orders using **only** a local `random.Random(seed)`

Then run `python -m lessons.run check 01`.

## Gotchas

- `round(2.675, 2)` is `2.67` in floating point. For real money, use `Decimal` or integer cents.
  Rosetta casts to `decimal(18,2)` in SQL for exactly this reason (`money_round` macro).
- A mutable default (`lines: list = []`) is shared by every instance. Use `field(default_factory=list)`.
- Seeding the global generator (`random.seed(42)`) "works" until a library you import also uses it.

## Interview questions

**Q: How do you test a pipeline when you can't use production data?**
A: Generate synthetic data with a seeded generator and hand-built scenarios that have known
answers. Inject the problems you expect (duplicates, late data, nulls) at known rates and record
them in a ground-truth manifest so tests can check you caught every one.

**Q: Why `frozen=True`?**
A: Immutability. Master data shouldn't change mid-run, and frozen dataclasses are hashable, so
they can go in sets and be dict keys.

**Q: Why not `random.seed()`?**
A: It seeds shared global state. Any other code that draws from it shifts your sequence. A local
`random.Random(seed)` is isolated.

**Q: Float vs Decimal for money?**
A: Floats are binary approximations; sums drift by fractions of a cent. Use `Decimal` or integer
cents in code and a fixed-point `DECIMAL(18,2)` type in the warehouse.