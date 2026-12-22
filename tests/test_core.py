from collections import Counter
from contextlib import closing
from sqlite3 import DatabaseError, OperationalError
from threading import Event

import pytest

from benchmarks.cases import CASES
from querypilot import data, retrieval, sql
from querypilot.agent import DEFAULT_MODEL, Fixture, investigate, report
from querypilot.evaluation import equivalent
from querypilot.store import get, prior_state, record, save


@pytest.fixture(autouse=True)
def snapshots(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "ROOT", tmp_path)
    data.initialize()


def test_schema_catalog_and_rank():
    meta = data.schema("commerce")
    assert len(meta["tables"]) == 5
    assert {"from": "customer_id", "to": "id", "table": "customers"} in meta["tables"]["orders"]["relationships"]
    assert any(column["nullable"] for column in data.schema("operations")["tables"]["shipments"]["columns"])
    found = retrieval.rank(meta, "Monthly gross sales of products from paid orders")
    assert {"orders", "order_items"} <= set(found["tables"])
    assert "gross sales" in found["glossary"]
    assert len(meta["sha256"]) == 64
    assert {"orders", "order_items", "refunds"} <= set(retrieval.rank(meta, "total net sales for paid orders")["tables"])


@pytest.mark.parametrize("dataset,_,question,reference,ordered", CASES.values(), ids=CASES.keys())
def test_frozen_reference(dataset, _, question, reference, ordered):
    if reference in {"clarify", "reject"}:
        assert question
    else:
        result = sql.run(dataset, reference)
        assert not result["truncated"]
        assert result["columns"]


@pytest.mark.parametrize("statement", [
    "DELETE FROM orders", "DROP TABLE orders", "UPDATE orders SET status='paid'",
    "SELECT id FROM orders; SELECT id FROM customers", "PRAGMA table_info(orders)",
    "SELECT name FROM sqlite_schema", "SELECT id FROM main.orders",
    "SELECT load_extension('ignored')", "SELECT randomblob(5)", "ATTACH DATABASE 'ignored' AS demo",
    "CREATE TABLE ignored (id INT)", "BEGIN", "SELECT * FROM pragma_table_info('orders')",
    "WITH changes AS (DELETE FROM orders) SELECT * FROM changes", "SELECT * FROM orders " + " " * 12000,
])
def test_query_boundary_denies_prohibited_operations(statement):
    with pytest.raises(sql.QueryError):
        sql.run("commerce", statement)


def test_readonly_open_and_runtime_policy():
    with closing(data.connect("commerce")) as db:
        with pytest.raises(OperationalError, match="readonly"):
            db.execute("DELETE FROM orders")
        sql.configure(db, {"orders"}, 10**12, None)
        with pytest.raises(DatabaseError, match="not authorized"):
            db.execute("SELECT randomblob(5)")
        assert db.execute("SELECT count(*) FROM orders").fetchone() == (144,)


def test_cte_window_and_null():
    result = sql.run("operations", """WITH open_orders AS (
      SELECT id, delivered_on FROM shipments WHERE delivered_on IS NULL
      ) SELECT id, delivered_on, row_number() OVER (ORDER BY id) FROM open_orders ORDER BY id""")
    assert len(result["rows"]) == 8
    assert result["rows"][0] == [113, None, 1]


def test_limits_and_cancel():
    truncated = sql.run("commerce", "SELECT a.id,b.id FROM orders a CROSS JOIN orders b")
    assert truncated["truncated"] and len(truncated["rows"]) == sql.ROW_LIMIT
    with pytest.raises(sql.QueryError, match="timed out"):
        sql.run("commerce", "SELECT count(*) FROM orders a CROSS JOIN orders b CROSS JOIN orders c", timeout=0)
    event = Event()
    event.set()
    with pytest.raises(sql.QueryError, match="cancelled"):
        sql.run("commerce", "SELECT count(*) FROM orders", cancel=event)


def test_correction_and_security_terminal():
    repaired = investigate("commerce", "Please correct this test.", DEFAULT_MODEL, "agent", Fixture())
    assert repaired["status"] == "complete"
    assert repaired["attempts"][0]["error"]["code"] == "sqlite_error"
    assert len(repaired["attempts"]) == 2
    direct = investigate("commerce", "Please correct this test.", DEFAULT_MODEL, "direct", Fixture())
    assert direct["status"] == "failed" and len(direct["attempts"]) == 1
    rejected = investigate("commerce", "Delete orders", DEFAULT_MODEL, "agent", Fixture())
    assert rejected["status"] == "reject" and len(rejected["attempts"]) == 1


def test_evidence_and_followup_context():
    item = record(investigate("commerce", "Show gross sales.", DEFAULT_MODEL, "agent", Fixture()))
    assert save(item["id"]) and get(item["id"])["saved"]
    assert prior_state(item["id"], "commerce")["question"] == item["question"]
    with pytest.raises(ValueError, match="same dataset"):
        prior_state(item["id"], "operations")


def result(rows, columns=("metric",)):
    return {"rows": rows, "columns": columns, "truncated": False}


def test_result_semantics_and_report():
    assert equivalent(result([[1], [None], [1.0]]), result([[1.0], [1], [None]]), False)
    assert not equivalent(result([[1], [None], [1]]), result([[1], [""], [1]]), False)
    assert not equivalent(result([[1], [None]]), result([[None], [1]]), True)
    assert not equivalent(result([[1], [1]]), result([[1], [2]]), False)
    assert equivalent(result([[14, "Team"]], ("count", "plan")),
                      result([["Team", 14]], ("plan", "count")), False, flexible_columns=True)
    answer = sql.run("commerce", "SELECT count(*) AS orders FROM orders")
    report_data = report(answer)
    assert report_data["chart"]["kind"] == "kpi"
    assert report_data["facts"][0]["max"] == 144


def test_references_against_snapshot_invariants():
    with closing(data.connect("commerce")) as db:
        statuses = dict(db.execute("SELECT id,status FROM orders"))
        refunds = dict(db.execute("SELECT item_id,amount FROM refunds"))
        net = sum(qty * price - refunds.get(item, 0)
                  for item, order, qty, price in db.execute("SELECT id,order_id,quantity,unit_price FROM order_items")
                  if statuses[order] == "paid")
        assert sql.run("commerce", CASES["commerce-07"][3])["rows"] == [[net]]
    with closing(data.connect("subscriptions")) as db:
        plans = dict(db.execute("SELECT id,name FROM plans"))
        active = Counter(plans[plan] for plan, ended in db.execute("SELECT plan_id,ended_on FROM subscriptions")
                         if ended is None)
        assert dict(sql.run("subscriptions", CASES["subscriptions-03"][3])["rows"]) == active
    with closing(data.connect("operations")) as db:
        warehouses = dict(db.execute("SELECT id,name FROM warehouses"))
        late = Counter(warehouses[wid] for wid, promised, delivered in db.execute(
            "SELECT warehouse_id,promised_on,delivered_on FROM shipments"
        ) if delivered and delivered > promised)
        assert dict(sql.run("operations", CASES["operations-03"][3])["rows"]) == late
