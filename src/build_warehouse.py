"""
Load raw CSVs into a SQLite warehouse with three layers:
    raw_*      -> exactly what the exports contained
    core_*     -> cleaned, de-duplicated, typed
    semantic   -> KPI views the dashboard reads

Usage:
    python src/build_warehouse.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "warehouse.db"
SQL_DIR = ROOT / "sql"

RAW_TABLES = {
    "raw_orders": "orders.csv",
    "raw_order_lines": "order_lines.csv",
    "raw_sessions": "sessions.csv",
    "raw_meta_ads": "meta_ads.csv",
    "raw_products": "products.csv",
    "raw_inventory_receipts": "inventory_receipts.csv",
}


def main():
    DB_PATH.unlink(missing_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        for table, file in RAW_TABLES.items():
            df = pd.read_csv(RAW_DIR / file)
            df.to_sql(table, con, index=False)
            print(f"loaded {table:<16} {len(df):>6,} rows")
        con.executescript("""
            DROP TABLE IF EXISTS etl_runs;
            CREATE TABLE etl_runs AS
            SELECT DATETIME('now') AS loaded_at,
                   (SELECT MAX(created_at) FROM raw_orders) AS latest_source_record;""")
        for sql_file in sorted(SQL_DIR.glob("*.sql")):
            con.executescript(sql_file.read_text())
            print(f"ran {sql_file.name}")
    print(f"warehouse ready: {DB_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
