"""
Data-quality tests for the warehouse.

Checks the raw layer for problems, then confirms the core layer fixed them and
still reconciles back to the source (source-to-target validation).
Writes a Markdown report to reports/data_quality_report.md.

Usage:
    python tests/validate_warehouse.py
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.db"
REPORT = ROOT / "reports" / "data_quality_report.md"

# (layer, test name, SQL returning a single number, expectation, kind)
#  kind = "detect": we EXPECT to find issues in raw (count > 0 is informative, not a failure)
#  kind = "assert": must equal the expectation or the test fails
TESTS = [
    ("raw", "Duplicate order_id rows",
     "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders", 0, "detect"),
    ("raw", "Orders missing customer_id",
     "SELECT COUNT(*) FROM raw_orders WHERE customer_id IS NULL", 0, "detect"),
    ("raw", "Orders where total != gross - discounts + shipping + taxes",
     """SELECT COUNT(*) FROM raw_orders
        WHERE ABS(total_sales - (gross_sales - discounts + shipping + taxes)) > 0.01""", 0, "detect"),

    ("core", "Primary key unique (order_id)",
     "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM core_orders", 0, "assert"),
    ("core", "No NULL customer_id",
     "SELECT COUNT(*) FROM core_orders WHERE customer_id IS NULL", 0, "assert"),
    ("core", "Row count = distinct orders in raw (source-to-target)",
     """SELECT (SELECT COUNT(*) FROM core_orders)
             - (SELECT COUNT(DISTINCT order_id) FROM raw_orders)""", 0, "assert"),
    ("core", "Gross sales reconcile to raw (de-duplicated)",
     """SELECT ROUND((SELECT SUM(gross_sales) FROM core_orders) -
                     (SELECT SUM(g) FROM (SELECT order_id, MAX(gross_sales) g
                                          FROM raw_orders GROUP BY order_id)), 2)""", 0, "assert"),
    ("core", "Order header gross = sum of its line items",
     """SELECT COUNT(*) FROM core_orders o
        JOIN (SELECT order_id, SUM(line_gross) s FROM core_order_lines GROUP BY order_id) l
          ON l.order_id = o.order_id
        WHERE ABS(o.gross_sales - l.s) > 0.01""", 0, "assert"),
    ("core", "Every order line has a parent order (referential integrity)",
     """SELECT COUNT(*) FROM core_order_lines l
        LEFT JOIN core_orders o ON o.order_id = l.order_id WHERE o.order_id IS NULL""", 0, "assert"),
    ("core", "No negative amounts",
     """SELECT COUNT(*) FROM core_orders
        WHERE gross_sales < 0 OR discounts < 0 OR shipping < 0 OR taxes < 0""", 0, "assert"),
    ("core", "Funnel is monotonic (cart >= checkout >= completed)",
     """SELECT COUNT(*) FROM core_sessions
        WHERE reached_checkout > added_to_cart OR completed_checkout > reached_checkout""", 0, "assert"),
    ("core", "Shipped date is never before order date",
     "SELECT COUNT(*) FROM core_orders WHERE days_to_ship < 0", 0, "assert"),
    ("core", "Refund never exceeds net sales",
     "SELECT COUNT(*) FROM core_orders WHERE refund_amount > net_sales + 0.01", 0, "assert"),
    ("core", "Every product has a unit cost (needed for margin KPIs)",
     "SELECT COUNT(*) FROM core_products WHERE unit_cost IS NULL", 0, "assert"),
    ("core", "Ad clicks never exceed impressions",
     "SELECT COUNT(*) FROM core_meta_ads WHERE link_clicks > impressions", 0, "assert"),
]


def main() -> int:
    failures = 0
    lines = ["# Data Quality Report", "",
             "| Layer | Test | Result | Status |", "|---|---|---|---|"]
    with sqlite3.connect(DB_PATH) as con:
        for layer, name, sql, expected, kind in TESTS:
            value = con.execute(sql).fetchone()[0] or 0
            if kind == "detect":
                status = "found, handled in core" if value != expected else "clean"
            else:
                ok = value == expected
                failures += not ok
                status = "PASS" if ok else "FAIL"
            lines.append(f"| {layer} | {name} | {value} | {status} |")
            print(f"[{status:>22}] {layer:<4} {name}: {value}")

        dq = con.execute("""
            WITH flagged AS (
                SELECT r.rowid,
                       (r.customer_id IS NULL)
                    OR (ABS(r.total_sales - (r.gross_sales - r.discounts + r.shipping + r.taxes)) > 0.01)
                    OR (r.rowid NOT IN (SELECT MIN(rowid) FROM raw_orders GROUP BY order_id)) AS bad
                FROM raw_orders r)
            SELECT
              (SELECT ROUND(100.0 * SUM(NOT bad) / COUNT(*), 1) FROM flagged),
              (SELECT ROUND(100.0 * (COUNT(*) - COUNT(DISTINCT order_id)) / COUNT(*), 2) FROM raw_orders),
              (SELECT ROUND(SUM(total_sales_reported) - SUM(total_sales), 2) FROM core_orders),
              (SELECT latest_source_record FROM etl_runs),
              (SELECT loaded_at FROM etl_runs)
        """).fetchone()

    lines += ["", "## Data-quality KPIs", "",
              "| KPI | Value |", "|---|---|",
              f"| Raw order records passing all checks | {dq[0]}% |",
              f"| Duplicate rate (raw orders) | {dq[1]}% |",
              f"| Reconciliation variance: reported vs. recomputed total sales | ${dq[2]:,.2f} |",
              f"| Latest source record (freshness) | {dq[3]} |",
              f"| Warehouse loaded at (UTC) | {dq[4]} |"]
    print(f"\npassing records: {dq[0]}%  duplicate rate: {dq[1]}%  reconciliation variance: ${dq[2]}")
    lines += ["", f"**{len([t for t in TESTS if t[4] == 'assert']) - failures} of "
                  f"{len([t for t in TESTS if t[4] == 'assert'])} core tests passed.**"]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n")
    print(f"\nreport written to {REPORT.relative_to(ROOT)}")
    return failures


if __name__ == "__main__":
    raise SystemExit(main())
