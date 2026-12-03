import pandas as pd

from lessons._harness import load_module


def good_df():
    return pd.DataFrame({
        "order_id": ["ORD-1", "ORD-2", "ORD-3", "ORD-4"],
        "channel_id": ["store", "online", "bopis", "store"],
        "order_ts": ["2026-11-03 14:15:00", "2026-11-05T01:00:00Z", "2026-11-04 09:00:00", "2026-11-04 10:00:00"],
        "amount": ["100.00", "60.00", "10.00", "25.00"],
        "customer_id": ["C1", "", "C3", "C4"],
    })


def run(d, c):
    m = load_module(d / "gate.py")
    s = pd.Series

    def not_null():
        assert m.check_not_null(s(["a", None, "", "  ", "b"])) == 3, "None, '' and whitespace all count as null"
        assert m.check_not_null(s(["a", "b"])) == 0
    c.case("check_not_null counts None and empty strings", not_null)

    def unique():
        assert m.check_unique(s(["A", "B", "A", "C", "A"])) == 3, "all 3 'A' rows are part of a duplicate"
        assert m.check_unique(s(["A", "", "", "B"])) == 0, "blanks are not duplicates of each other"
    c.case("check_unique flags every row in a duplicate group, ignores blanks", unique)

    def in_set():
        assert m.check_in_set(s(["store", "kiosk", "", "online"]), ["store", "online", "bopis"]) == 1
    c.case("check_in_set catches unknown codes", in_set)

    def regex():
        rx = r"\d{4}-\d{2}-\d{2}"
        assert m.check_regex(s(["2026-11-03", "11/03/2026", "2026-11-03x", ""]), rx) == 2, \
            "'11/03/2026' and '2026-11-03x' fail a FULL match"
    c.case("check_regex uses a full match", regex, "re.fullmatch, not re.match or re.search")

    def between():
        assert m.check_between(s(["10", "-5", "abc", "20000", "", "0.01"]), 0.01, 10000) == 3
    c.case("check_between rejects non-numbers and out-of-range values", between)

    def clean_passes():
        r = m.validate(good_df(), m.ORDERS_SUITE)
        assert r.passed, f"clean data should pass, critical failures: {r.critical_failures}"
        assert len(r.results) == len(m.ORDERS_SUITE["expectations"])
        assert m.route(good_df(), m.ORDERS_SUITE) == "load"
    c.case("clean batch -> load", clean_passes)

    def warning_only():
        df = good_df()
        df["customer_id"] = ["", "", "C3", "C4"]          # 50% null > the 30% allowed by mostly=0.7
        r = m.validate(df, m.ORDERS_SUITE)
        assert r.passed and len(r.warnings) == 1, "a warning-severity failure must NOT block the load"
    c.case("warning severity logs but still loads", warning_only)

    def mostly_threshold():
        df = good_df()                                    # 1 of 4 customer ids blank = 75% present >= 70%
        r = m.validate(df, m.ORDERS_SUITE)
        assert not r.warnings, "75% non-null meets mostly=0.7, so no warning"
    c.case("mostly=0.7 tolerates up to 30% nulls", mostly_threshold)

    def critical_quarantines():
        df = good_df()
        df.loc[1, "channel_id"] = "kiosk"
        assert m.route(df, m.ORDERS_SUITE) == "quarantine", "unknown channel is critical -> quarantine"
        df2 = good_df().drop(columns=["amount"])
        assert m.route(df2, m.ORDERS_SUITE) == "quarantine", "a missing column (schema drift) must quarantine"
    c.case("critical failure or schema drift -> quarantine", critical_quarantines)