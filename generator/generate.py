"""Build the synthetic retailer and write raw source extracts.

Usage:
  python -m generator.generate                         # full world from config.yml -> data/raw
  python -m generator.generate --scenarios-only        # only hand-built scenarios (golden tests)
  python -m generator.generate --out /tmp/raw --days 10 --scale 0.2
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, time, timedelta
from pathlib import Path

import yaml

from generator.entities import REPO_ROOT, MessConfig, World
from generator.scenarios import build_all
from generator.sources.gl import build_gl
from generator.sources.pos import add_order
from generator.sources.returns import add_return
from generator.sources.wms import add_shipment

DEFAULT_CONFIG = Path(__file__).with_name("config.yml")
DEFAULT_OUT = REPO_ROOT / "data" / "raw"
SCENARIO_AS_OF = date(2026, 11, 30)

# Relative popularity of products (by oms_sku)
WEIGHTS = {"JKT-100": 6, "SWT-060": 8, "SCK-010": 10, "HPH-150": 4, "BTS-080": 5, "TEE-025": 12,
           "JNS-070": 8, "BAG-120": 3, "SPK-090": 3, "SNK-110": 5, "CAP-020": 6, "WCH-200": 2}
MULTI_UNIT = {"SCK-010", "TEE-025", "CAP-020"}


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def _rand_time(rng, start_hour: int, end_hour: int) -> time:
    minutes = rng.randint(start_hour * 60, end_hour * 60 - 1)
    return time(minutes // 60, minutes % 60, rng.randint(0, 59))


def _pick_lines(world: World) -> list:
    rng = world.rng
    skus = list(WEIGHTS)
    chosen = rng.choices(skus, weights=[WEIGHTS[s] for s in skus], k=rng.choices([1, 2, 3], [70, 22, 8])[0])
    lines = {}
    for sku in chosen:
        qty = rng.choice([1, 1, 2, 3]) if sku in MULTI_UNIT else 1
        lines[sku] = lines.get(sku, 0) + qty
    return [(world.product(s), q) for s, q in lines.items()]


def simulate(world: World, cfg: dict, start: date, end: date, scale: float = 1.0) -> None:
    rng = world.rng
    stores = world.physical_stores()
    customers = [f"C{n:05d}" for n in range(1, cfg["customers"] + 1)]
    home_store = {c: rng.choice(stores).store_id for c in customers}
    rates = cfg["return_rates"]

    day = start
    while day <= end:
        for channel, base in cfg["orders_per_day"].items():
            n = max(0, round(base * scale * rng.uniform(0.75, 1.25)))
            for _ in range(n):
                customer = rng.choice(customers)
                if channel == "store":
                    anonymous = rng.random() < cfg["anonymous_customer_rate"]
                    customer_id = None if anonymous else customer
                    store_id = home_store[customer] if not anonymous and rng.random() < 0.7 else rng.choice(stores).store_id
                    when = datetime.combine(day, _rand_time(rng, 9, 21))
                elif channel == "online":
                    customer_id, store_id = customer, "WEB"
                    when = datetime.combine(day, _rand_time(rng, 0, 24))
                else:  # bopis
                    customer_id, store_id = customer, home_store[customer]
                    when = datetime.combine(day, _rand_time(rng, 7, 20))

                order = add_order(world, store_id=store_id, channel_id=channel, customer_id=customer_id,
                                  order_local=when, lines=_pick_lines(world))

                # ---- fulfillment
                if channel == "store":
                    shipped, node = when, store_id
                elif channel == "online":
                    shipped = datetime.combine(day + timedelta(days=rng.choice([1, 1, 2, 3])), _rand_time(rng, 8, 18))
                    node = "DC1"
                else:
                    shipped = datetime.combine(day + timedelta(days=1), _rand_time(rng, 10, 19))
                    node = store_id
                if shipped.date() > end:
                    continue  # still unshipped at extract time
                add_shipment(world, order, shipped, node=node)

                # ---- returns
                for line in order.lines:
                    if rng.random() >= rates[line.product.category]:
                        continue
                    ret_day = shipped.date() + timedelta(days=rng.randint(3, 30))
                    if ret_day > end:
                        continue
                    qty = rng.randint(1, line.quantity) if line.quantity > 1 else 1
                    ret_kwargs = dict(order=order, line=line, product=line.product, quantity=qty,
                                      customer_id=order.customer_id,
                                      item_condition="sellable" if rng.random() < cfg["sellable_rate"] else "damaged")
                    if channel == "online" and rng.random() < cfg["online_mail_return_share"]:
                        add_return(world, store_id="WEB", channel_id="online", receiving_node="DC1",
                                   refund_local=datetime.combine(ret_day, _rand_time(rng, 9, 17)), **ret_kwargs)
                        continue
                    ret_store = rng.choice(stores).store_id if channel == "online" else order.store_id
                    lose_link = (rng.random() < cfg["cross_channel_link_loss_rate"]) if channel == "online" \
                        else (rng.random() < cfg["receiptless_store_return_rate"])
                    exchange = (line.product.category == "apparel" and rng.random() < cfg["exchange_rate"])
                    ret_at = datetime.combine(ret_day, _rand_time(rng, 10, 20))
                    add_return(world, store_id=ret_store, channel_id="store", refund_local=ret_at,
                               keep_order_link=not lose_link, is_exchange=exchange, with_receipt=None, **ret_kwargs)
                    if exchange:
                        swap = add_order(world, store_id=ret_store, channel_id="store", customer_id=order.customer_id,
                                         order_local=ret_at, lines=[(line.product, qty)])
                        add_shipment(world, swap, ret_at, node=ret_store)
        day += timedelta(days=1)


def build_world(cfg: dict, scenarios_only: bool = False, days: int | None = None, scale: float = 1.0) -> tuple[World, date]:
    if scenarios_only:
        mess = MessConfig(utc_timestamp_rate=0.5, sku_drift_rate=0.5, gl_lag_days=cfg["mess"]["gl_lag_days"])
        world = World(mess, seed=cfg["seed"])
        build_all(world)
        return world, SCENARIO_AS_OF

    world = World(MessConfig.from_dict(cfg["mess"]), seed=cfg["seed"])
    start, end = cfg["start_date"], cfg["end_date"]
    as_of = cfg["as_of_date"]
    if days is not None:
        end = start + timedelta(days=days - 1)
        as_of = end + timedelta(days=1)
    simulate(world, cfg, start, end, scale=scale)
    if cfg.get("include_scenarios"):
        build_all(world)
    return world, as_of


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--scenarios-only", action="store_true")
    p.add_argument("--days", type=int, help="simulate only the first N days of the range")
    p.add_argument("--scale", type=float, default=1.0, help="multiply order volumes")
    p.add_argument("--seed", type=int)
    args = p.parse_args(argv)

    cfg = load_config(args.config)
    if args.seed is not None:
        cfg["seed"] = args.seed
    world, as_of = build_world(cfg, args.scenarios_only, args.days, args.scale)
    n_gl = build_gl(world, as_of=as_of)
    counts = world.write(args.out)
    print(f"Wrote raw extracts to {args.out} (as of {as_of}, {n_gl} GL entries)")
    for table, n in counts.items():
        print(f"  {table:<18} {n:>7,}")


if __name__ == "__main__":
    main()