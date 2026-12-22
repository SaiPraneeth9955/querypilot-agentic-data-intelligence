"""Versioned, deterministic synthetic snapshots and safe schema metadata."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

ROOT = Path(os.environ.get("QP_DATA", ".qp-data")).resolve()
VERSION = "synthetic-v1"
DOMAINS = {
    "commerce": ("Commerce", {
        "gross sales": "Sum order_items.quantity * order_items.unit_price for paid orders.",
        "net sales": "Gross sales minus paid-order refunds. Join refunds to order items at item grain.",
        "paid order": "orders.status = 'paid'. Pending and cancelled orders do not qualify.",
    }),
    "subscriptions": ("Subscriptions", {
        "active subscription": "subscriptions.ended_on IS NULL.",
        "collected revenue": "Sum invoices.amount where invoices.paid_on IS NOT NULL.",
        "usage": "usage_events.units, aggregated at account or plan grain as requested.",
    }),
    "operations": ("Operations", {
        "late delivery": "shipments.delivered_on > shipments.promised_on. Exclude undelivered shipments.",
        "on hand": "Sum inventory.units by warehouse and SKU.",
        "open shipment": "shipments.delivered_on IS NULL.",
    }),
}

DDL = {
    "commerce": """
CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL);
CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL);
CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id),
 ordered_on TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE order_items(id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
 product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL, unit_price INTEGER NOT NULL);
CREATE TABLE refunds(id INTEGER PRIMARY KEY, item_id INTEGER UNIQUE NOT NULL REFERENCES order_items(id),
 amount INTEGER NOT NULL, refunded_on TEXT NOT NULL);
CREATE INDEX orders_by_date ON orders(ordered_on);
""",
    "subscriptions": """
CREATE TABLE accounts(id INTEGER PRIMARY KEY, name TEXT NOT NULL, segment TEXT NOT NULL);
CREATE TABLE plans(id INTEGER PRIMARY KEY, name TEXT NOT NULL, monthly_price INTEGER NOT NULL);
CREATE TABLE subscriptions(id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id),
 plan_id INTEGER NOT NULL REFERENCES plans(id), started_on TEXT NOT NULL, ended_on TEXT);
CREATE TABLE invoices(id INTEGER PRIMARY KEY, subscription_id INTEGER NOT NULL REFERENCES subscriptions(id),
 issued_on TEXT NOT NULL, amount INTEGER NOT NULL, paid_on TEXT);
CREATE TABLE usage_events(id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id),
 event_on TEXT NOT NULL, units INTEGER NOT NULL);
CREATE INDEX invoices_by_date ON invoices(issued_on);
""",
    "operations": """
CREATE TABLE warehouses(id INTEGER PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL);
CREATE TABLE suppliers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL);
CREATE TABLE shipments(id INTEGER PRIMARY KEY, supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
 warehouse_id INTEGER NOT NULL REFERENCES warehouses(id), shipped_on TEXT NOT NULL,
 promised_on TEXT NOT NULL, delivered_on TEXT, cartons INTEGER NOT NULL);
CREATE TABLE inventory(warehouse_id INTEGER REFERENCES warehouses(id), sku TEXT NOT NULL,
 units INTEGER NOT NULL, PRIMARY KEY(warehouse_id, sku)) WITHOUT ROWID;
CREATE TABLE delivery_events(id INTEGER PRIMARY KEY, shipment_id INTEGER NOT NULL REFERENCES shipments(id),
 event_on TEXT NOT NULL, event_type TEXT NOT NULL);
CREATE INDEX shipments_by_date ON shipments(shipped_on);
""",
}

def day(offset: int) -> str:
    return (date(2024, 1, 1) + timedelta(days=offset)).isoformat()


def seed(db: sqlite3.Connection, dataset: str) -> None:
    if dataset == "commerce":
        db.executemany("INSERT INTO customers VALUES (?,?,?)", (
            (i, f"Customer {i:02}", ("North", "South", "West")[i % 3]) for i in range(1, 19)
        ))
        db.executemany("INSERT INTO products VALUES (?,?,?)", (
            (i, name, category) for i, (name, category) in enumerate([
                ("Field mug", "Kitchen"), ("Pour kettle", "Kitchen"), ("Desk lamp", "Lighting"),
                ("Reading light", "Lighting"), ("Canvas bag", "Travel"), ("Packing cube", "Travel"),
            ], 1)
        ))
        for i in range(1, 145):
            offset = i * 5
            status = "cancelled" if i % 13 == 0 else "pending" if i % 11 == 0 else "paid"
            db.execute("INSERT INTO orders VALUES (?,?,?,?)", (i, 1 + i * 5 % 18, day(offset), status))
            for j in range(1 + i % 3):
                item = i * 3 + j
                product = 1 + (i + j * 2) % 6
                price = (12, 42, 65, 31, 29, 16)[product - 1]
                db.execute("INSERT INTO order_items VALUES (?,?,?,?,?)", (item, i, product, 1 + i % 4, price))
                if status == "paid" and item % 17 == 0:
                    db.execute("INSERT INTO refunds VALUES (?,?,?,?)", (item, item, price, day(offset + 7)))
    elif dataset == "subscriptions":
        db.executemany("INSERT INTO plans VALUES (?,?,?)", [(1, "Starter", 19), (2, "Team", 49), (3, "Scale", 129)])
        for i in range(1, 37):
            segment = ("Small business", "Mid-market", "Enterprise")[i % 3]
            plan = 1 + (i + i // 7) % 3
            closed = i % 5 == 0
            db.execute("INSERT INTO accounts VALUES (?,?,?)", (i, f"Account {i:02}", segment))
            db.execute("INSERT INTO subscriptions VALUES (?,?,?,?,?)",
                       (i, i, plan, day(i * 4), day(i * 4 + 95) if closed else None))
            for month in range(3 if closed else 12):
                stamp = i * 4 + month * 30
                key = i * 12 + month
                paid = day(stamp + 3) if key % 11 else None
                db.execute("INSERT INTO invoices VALUES (?,?,?,?,?)",
                           (key, i, day(stamp), (19, 49, 129)[plan - 1], paid))
                db.execute("INSERT INTO usage_events VALUES (?,?,?,?)",
                           (key, i, day(stamp + 10), plan * (50 + i % 8 * 10 + month * 2)))
    else:
        db.executemany("INSERT INTO warehouses VALUES (?,?,?)",
                       [(1, "Harbor", "West"), (2, "Mesa", "South"), (3, "Pine", "North")])
        db.executemany("INSERT INTO suppliers VALUES (?,?,?)",
                       [(1, "Meridian", "US"), (2, "Ridge", "CA"), (3, "Acorn", "US"), (4, "Vale", "MX")])
        for i in range(1, 121):
            stamp = i * 3
            delivered = None if i > 112 else day(stamp + 3 + i % 5)
            db.execute("INSERT INTO shipments VALUES (?,?,?,?,?,?,?)",
                       (i, 1 + i % 4, 1 + i % 3, day(stamp), day(stamp + 5), delivered, 8 + i % 13 * 3))
            db.execute("INSERT INTO delivery_events VALUES (?,?,?,?)", (i * 2, i, day(stamp), "dispatched"))
            if delivered:
                db.execute("INSERT INTO delivery_events VALUES (?,?,?,?)", (i * 2 + 1, i, delivered, "delivered"))
        db.executemany("INSERT INTO inventory VALUES (?,?,?)", (
            (warehouse, f"SKU-{sku:03}", (sku * warehouse * 17) % 130)
            for warehouse in range(1, 4) for sku in range(1, 21)
        ))


def initialize() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    for dataset, ddl in DDL.items():
        target = dataset_path(dataset)
        if target.exists():
            continue
        temporary = target.with_suffix(f".{uuid4().hex}.tmp")
        try:
            with closing(sqlite3.connect(temporary)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.executescript(ddl)
                with db:
                    seed(db, dataset)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def dataset_path(dataset: str) -> Path:
    if dataset not in DOMAINS:
        raise ValueError("Unknown dataset")
    return ROOT / f"{dataset}-{VERSION}.sqlite"


def connect(dataset: str) -> sqlite3.Connection:
    return sqlite3.connect(f"{dataset_path(dataset).as_uri()}?mode=ro", uri=True, timeout=1.0)


def fingerprint(dataset: str) -> str:
    return hashlib.sha256(dataset_path(dataset).read_bytes()).hexdigest()


def schema(dataset: str) -> dict:
    with closing(connect(dataset)) as db:
        names = db.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
        tables = {}
        for (name,) in names:
            columns = [{"name": c, "type": t, "nullable": not (required or pk), "primary_key": bool(pk)}
                       for _, c, t, required, _, pk in db.execute("SELECT * FROM pragma_table_info(?)", (name,))]
            relations = [{"table": target, "from": source, "to": column}
                         for _, _, target, source, column, *_ in db.execute("SELECT * FROM pragma_foreign_key_list(?)", (name,))]
            indexes = [row[1] for row in db.execute("SELECT * FROM pragma_index_list(?)", (name,))]
            tables[name] = {"description": name.replace("_", " ").capitalize(), "columns": columns,
                            "relationships": relations, "indexes": indexes}
    label, glossary = DOMAINS[dataset]
    return {"id": dataset, "label": label, "version": VERSION, "sha256": fingerprint(dataset),
            "synthetic": True, "tables": tables, "glossary": glossary}
