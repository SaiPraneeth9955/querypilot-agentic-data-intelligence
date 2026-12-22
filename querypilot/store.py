"""Evidence storage shared by HTTP and MCP."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4

from . import data


def open_store() -> sqlite3.Connection:
    data.ROOT.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(data.ROOT / "evidence.sqlite", timeout=5)
    db.execute("""CREATE TABLE IF NOT EXISTS evidence(
      id TEXT PRIMARY KEY, created TEXT NOT NULL, dataset TEXT NOT NULL,
      parent TEXT REFERENCES evidence(id), saved INTEGER NOT NULL DEFAULT 0,
      payload TEXT NOT NULL
    )""")
    db.execute("PRAGMA foreign_keys=ON")
    return db


def record(payload: dict, parent: str | None = None, identity: str | None = None) -> dict:
    identity = identity or uuid4().hex
    created = datetime.now(timezone.utc).isoformat()
    with closing(open_store()) as db, db:
        db.execute("INSERT INTO evidence(id,created,dataset,parent,payload) VALUES (?,?,?,?,?)",
                   (identity, created, payload["dataset"], parent, json.dumps(payload, allow_nan=False)))
    return {**payload, "id": identity, "created": created, "parent": parent, "saved": False}


def get(identity: str) -> dict | None:
    with closing(open_store()) as db:
        row = db.execute("SELECT created,parent,saved,payload FROM evidence WHERE id=?", (identity,)).fetchone()
    if row:
        created, parent, saved, payload = row
        return {**json.loads(payload), "id": identity, "created": created, "parent": parent, "saved": bool(saved)}
    return None


def save(identity: str) -> bool:
    with closing(open_store()) as db, db:
        return db.execute("UPDATE evidence SET saved=1 WHERE id=?", (identity,)).rowcount == 1


def history(dataset: str | None = None) -> list[dict]:
    with closing(open_store()) as db:
        rows = db.execute(
            """SELECT id,created,dataset,parent,saved,
                json_extract(payload,'$.question'),json_extract(payload,'$.status')
                FROM evidence WHERE (? IS NULL OR dataset=?) ORDER BY created DESC LIMIT 60""",
            (dataset, dataset)
        ).fetchall()
    return [dict(zip(("id", "created", "dataset", "parent", "saved", "question", "status"), row, strict=True))
            for row in rows]


def prior_state(identity: str | None, dataset: str) -> dict | None:
    if identity is None:
        return None
    item = get(identity)
    if not item or item["dataset"] != dataset or item.get("snapshot") != data.fingerprint(dataset):
        raise ValueError("Follow-up must reference the same dataset snapshot.")
    candidate = next((a["candidate"] for a in reversed(item.get("attempts", [])) if "candidate" in a), {})
    return {"question": item["question"], "intent": candidate.get("intent"),
            "executed_sql": item.get("result", {}).get("executed_sql"),
            "result_columns": item.get("result", {}).get("columns"),
            "prior_clarification": item.get("message") if item["status"] == "clarify" else None}
