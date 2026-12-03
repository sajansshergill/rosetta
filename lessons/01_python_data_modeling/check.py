import random

from lessons._harness import load_module


def run(d, c):
    m = load_module(d / "models.py")
    jacket = m.CATALOG[0]
    socks = m.CATALOG[2]

    def amount():
        assert m.OrderLine(jacket, 1).amount == 100.00, "1 jacket should be 100.00"
        assert m.OrderLine(socks, 3).amount == 30.00, "3 socks should be 30.00"
        odd = m.Product("PX", "X", "misc", 19.999)
        assert m.OrderLine(odd, 3).amount == 60.0, "amount should be rounded to cents"
    c.case("OrderLine.amount multiplies and rounds", amount, "round(price * qty, 2)")

    def ids():
        f = m.IdFactory()
        got = [f.next("ORD"), f.next("ORD"), f.next("RFD"), f.next("ORD")]
        assert got == ["ORD-0000001", "ORD-0000002", "RFD-0000001", "ORD-0000003"], f"got {got}"
    c.case("IdFactory keeps one zero-padded counter per prefix", ids)

    def deterministic():
        a, b = m.generate_orders(20, seed=7), m.generate_orders(20, seed=7)
        assert len(a) == 20, f"expected 20 orders, got {len(a)}"
        assert [o.total for o in a] == [o.total for o in b], "same seed must give identical orders"
        assert a[0].order_id == "ORD-0000001"
    c.case("same seed -> identical data", deterministic, "use random.Random(seed), not the global random")

    def different_seed():
        a, b = m.generate_orders(20, seed=7), m.generate_orders(20, seed=8)
        assert [o.total for o in a] != [o.total for o in b], "different seeds should give different data"
    c.case("different seed -> different data", different_seed)

    def isolated():
        random.seed(123)
        expected = random.random()
        random.seed(123)
        m.generate_orders(5, seed=1)
        assert random.random() == expected, "generate_orders touched the GLOBAL random generator"
    c.case("doesn't touch global random state", isolated, "only call methods on your local rng")

    def lines_valid():
        for o in m.generate_orders(50, seed=3):
            assert 1 <= len(o.lines) <= 3
            skus = [line.product.sku for line in o.lines]
            assert len(skus) == len(set(skus)), "products within an order should be distinct"
            assert all(1 <= line.quantity <= 3 for line in o.lines)
    c.case("orders have 1-3 distinct products, qty 1-3", lines_valid)