"""
Generate a SYNTHETIC e-commerce launch dataset.

The columns mirror real Shopify + Meta Ads exports, but every value here is
randomly generated. No real company data is included.

A few data-quality problems are injected on purpose (duplicate rows, a missing
customer id, a total that doesn't add up) so the validation step has
something real to catch.

Usage:
    python src/generate_data.py            # writes CSVs to data/raw/
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
DAYS = 90
START = pd.Timestamp("2026-03-01")
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

rng = np.random.default_rng(SEED)

PRODUCTS = pd.DataFrame(
    {
        "product_id": ["P01", "P02", "P03", "P04", "P05"],
        "product_name": [
            "Ribbed Knit Cardigan",
            "Crossover Knit Hoodie",
            "Pointelle Cardigan",
            "Cable Knit Vest",
            "Chunky Knit Scarf",
        ],
        "unit_price": [64.00, 72.00, 58.00, 48.00, 32.00],
        "unit_cost": [22.40, 26.50, 19.70, 17.30, 10.90],      # landed cost per unit
        "units_received": [110, 100, 80, 70, 70],           # initial production run
        "popularity": [0.30, 0.26, 0.20, 0.14, 0.10],
    }
)
COLORS = ["Berry", "Olive", "Periwinkle", "Almond", "Buttercup"]

SOURCES = ["meta_paid", "instagram_organic", "facebook_organic", "tiktok_organic", "direct", "google"]
SOURCE_WEIGHTS = [0.38, 0.22, 0.10, 0.10, 0.14, 0.06]
# Relative likelihood that a session from each source converts
SOURCE_CONV_MULT = {"meta_paid": 0.8, "instagram_organic": 1.1, "facebook_organic": 1.0,
                    "tiktok_organic": 0.6, "direct": 1.8, "google": 1.4}

DEVICES = ["mobile", "desktop", "tablet"]
DEVICE_WEIGHTS = [0.78, 0.20, 0.02]
REGIONS = ["Northeast US", "Mid-Atlantic US", "South US", "Midwest US", "West US", "International"]
REGION_WEIGHTS = [0.18, 0.34, 0.16, 0.10, 0.12, 0.10]

TAX_RATE = 0.06
SHIPPING_FEE = 5.99
FREE_SHIPPING_MIN = 100.0
LAUNCH_CODE_PCT = 0.15


def daily_session_counts() -> np.ndarray:
    """Launch spike, decay, then a bump when a second ad creative goes live."""
    days = np.arange(DAYS)
    base = 60 + 220 * np.exp(-days / 3.0)
    bump = 70 * np.exp(-((days - 14) ** 2) / 18.0) + 90 * np.exp(-((days - 52) ** 2) / 12.0)
    noise = rng.normal(0, 10, DAYS)
    return np.clip(base + bump + noise, 20, None).round().astype(int)


def make_sessions() -> pd.DataFrame:
    rows, sid = [], 1
    for d, n in enumerate(daily_session_counts()):
        date = START + pd.Timedelta(days=d)
        for _ in range(n):
            source = rng.choice(SOURCES, p=SOURCE_WEIGHTS)
            device = rng.choice(DEVICES, p=DEVICE_WEIGHTS)
            mult = SOURCE_CONV_MULT[source] * (1.3 if device == "desktop" else 1.0)
            atc = rng.random() < 0.055 * mult
            checkout = atc and rng.random() < 0.70
            completed = checkout and rng.random() < 0.62
            rows.append(
                {
                    "session_id": f"S{sid:06d}",
                    "session_date": date.date().isoformat(),
                    "traffic_source": source,
                    "device_type": device,
                    "region": rng.choice(REGIONS, p=REGION_WEIGHTS),
                    "added_to_cart": int(atc),
                    "reached_checkout": int(checkout),
                    "completed_checkout": int(completed),
                }
            )
            sid += 1
    return pd.DataFrame(rows)


def make_orders(sessions: pd.DataFrame):
    orders, lines = [], []
    customers: list[str] = []
    oid = 1001

    def build_order(date, channel, source, device, session_id):
        nonlocal oid
        # returning customer?
        repeat_p = min(0.30, 0.05 + len(customers) / 600)
        if customers and rng.random() < repeat_p:
            cust = rng.choice(customers)
            returning = 1
        else:
            cust = f"C{len(customers) + 1:05d}"
            customers.append(cust)
            returning = 0

        n_items = rng.choice([1, 2, 3], p=[0.72, 0.22, 0.06])
        picks = PRODUCTS.sample(n=n_items, weights="popularity", random_state=int(rng.integers(1e9)))
        gross = 0.0
        for i, (_, p) in enumerate(picks.iterrows(), start=1):
            qty = 1
            line_gross = p.unit_price * qty
            gross += line_gross
            lines.append(
                {
                    "order_id": oid,
                    "line_number": i,
                    "product_id": p.product_id,
                    "product_name": p.product_name,
                    "variant": rng.choice(COLORS),
                    "quantity": qty,
                    "unit_price": p.unit_price,
                    "line_gross": round(line_gross, 2),
                }
            )
        # launch-week discount code
        early = (pd.Timestamp(date) - START).days < 7
        discount = round(gross * LAUNCH_CODE_PCT, 2) if (early and rng.random() < 0.7) else 0.0
        net = gross - discount
        shipping = 0.0 if channel == "pos" or net >= FREE_SHIPPING_MIN else SHIPPING_FEE
        taxes = round(net * TAX_RATE, 2)
        total = round(net + shipping + taxes, 2)
        created = pd.Timestamp(f"{date} {rng.integers(7, 23):02d}:{rng.integers(0, 60):02d}:00")
        recent = (pd.Timestamp(date) - START).days >= DAYS - 4
        fulfilled = int(rng.random() < (0.55 if recent else 0.995))
        ship_days = int(rng.choice([0, 1, 2, 3, 4, 5], p=[0.05, 0.30, 0.30, 0.20, 0.10, 0.05]))
        shipped_at = (created + pd.Timedelta(days=ship_days)).date().isoformat() if channel == "online_store" and fulfilled else None
        returned = int(channel == "online_store" and fulfilled and rng.random() < 0.06)
        refund = round(net, 2) if returned else 0.0
        fee = round(total * 0.029 + 0.30, 2) if channel == "online_store" else round(total * 0.026 + 0.10, 2)
        ship_cost = round(rng.uniform(6.0, 9.0), 2) if channel == "online_store" else 0.0
        orders.append(
            {
                "order_id": oid,
                "created_at": created.strftime("%Y-%m-%d %H:%M:%S"),
                "customer_id": cust,
                "sales_channel": channel,
                "session_id": session_id,
                "traffic_source": source,
                "device_type": device,
                "gross_sales": round(gross, 2),
                "discounts": discount,
                "shipping": shipping,
                "taxes": taxes,
                "total_sales": total,
                "is_returning_customer": returning,
                "fulfilled": fulfilled,
                "shipped_at": shipped_at,
                "shipping_label_cost": ship_cost,
                "payment_fees": fee,
                "is_returned": returned,
                "refund_amount": refund,
            }
        )
        oid += 1

    # online orders come from sessions that completed checkout
    for s in sessions[sessions.completed_checkout == 1].itertuples():
        build_order(s.session_date, "online_store", s.traffic_source, s.device_type, s.session_id)

    # a weekend pop-up market (point of sale) on days 6 and 20
    for d in (6, 20, 48, 76):
        date = (START + pd.Timedelta(days=d)).date().isoformat()
        for _ in range(rng.integers(4, 8)):
            build_order(date, "pos", "in_person", "pos_terminal", None)

    return pd.DataFrame(orders), pd.DataFrame(lines)


def make_meta_ads(sessions: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    paid_sessions = sessions[sessions.traffic_source == "meta_paid"].groupby("session_date").size()
    paid_orders = orders[orders.traffic_source == "meta_paid"].copy()
    paid_orders["d"] = paid_orders.created_at.str[:10]
    po = paid_orders.groupby("d").agg(purchases=("order_id", "count"), value=("total_sales", "sum"))

    rows = []
    for d in range(DAYS):
        date = (START + pd.Timedelta(days=d)).date().isoformat()
        creatives = ["Creative A - Lifestyle Video"] + (["Creative B - Product Carousel"] if d >= 12 else [])
        clicks_total = int(paid_sessions.get(date, 0) * rng.uniform(1.05, 1.25))  # clicks > landed sessions
        purchases_total = int(po.purchases.get(date, 0))
        value_total = float(po.value.get(date, 0.0))
        shares = rng.dirichlet(np.ones(len(creatives)) * 4)
        for c, share in zip(creatives, shares):
            clicks = int(round(clicks_total * share))
            ctr = rng.uniform(0.012, 0.022) if "A" in c[:10] else rng.uniform(0.018, 0.030)
            rows.append(
                {
                    "date": date,
                    "campaign": "Launch - Prospecting",
                    "ad_name": c,
                    "amount_spent": round(rng.uniform(12, 22) * (1 if len(creatives) == 1 else 0.6), 2),
                    "impressions": int(clicks / ctr) if clicks else int(rng.integers(300, 600)),
                    "link_clicks": clicks,
                    "purchases": int(round(purchases_total * share)),
                    "purchase_value": round(value_total * share, 2),
                }
            )
    return pd.DataFrame(rows)


def inject_quality_issues(orders: pd.DataFrame) -> pd.DataFrame:
    """Deliberate problems the validation step should catch."""
    o = orders.copy()
    dupes = o.sample(2, random_state=SEED)                      # duplicate export rows
    o = pd.concat([o, dupes], ignore_index=True)
    o.loc[o.sample(1, random_state=SEED + 1).index, "customer_id"] = None   # missing key
    bad = o.sample(1, random_state=SEED + 2).index
    o.loc[bad, "total_sales"] = o.loc[bad, "total_sales"] + 10.00          # total doesn't reconcile
    return o


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sessions = make_sessions()
    orders, lines = make_orders(sessions)
    ads = make_meta_ads(sessions, orders)
    orders = inject_quality_issues(orders)

    sessions.to_csv(RAW_DIR / "sessions.csv", index=False)
    orders.to_csv(RAW_DIR / "orders.csv", index=False)
    lines.to_csv(RAW_DIR / "order_lines.csv", index=False)
    ads.to_csv(RAW_DIR / "meta_ads.csv", index=False)
    PRODUCTS.drop(columns=["popularity", "units_received"]).to_csv(RAW_DIR / "products.csv", index=False)
    PRODUCTS[["product_id", "units_received"]].to_csv(RAW_DIR / "inventory_receipts.csv", index=False)

    print(f"sessions: {len(sessions):,}  orders: {len(orders):,}  "
          f"order lines: {len(lines):,}  ad rows: {len(ads):,}")


if __name__ == "__main__":
    main()
