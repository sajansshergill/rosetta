
# Jacket walkthrough

A customer buys a **$100 jacket** on Tuesday Nov 3 (week of Nov 2) in Boston (S01) and returns it Wednesday Nov 11 (week of Nov 9).

| Metric | Owner | Week of Nov 2 | Week of Nov 9 |
|---|---|---|---|
| `gross_sales` | Marketing | $100 | $0 |
| `net_sales` | Merchandising | $100 | –$100 |
| `net_sales_cohort` | Marketing | $0 | $0 |
| `recognized_revenue` | Finance | $80 | –$80 |
| `units_shipped` | Warehouse | 1 | 0 (+1 restock) |

## Why they differ

1. **Gross** dates by order/purchase.
2. **Net** dates the refund on the return day, so week 2 goes negative.
3. **Cohort net** attributes the refund back to the purchase week → both weeks net to zero over the life of the order.
4. **Recognized** uses the GL: 20% apparel reserve at fulfillment, released at refund, with a 2-day posting lag.
5. **Units shipped** ignore money entirely.

Reproduce:

```bash
python -m generator.generate --scenarios-only
make bronze gold reconcile
```
