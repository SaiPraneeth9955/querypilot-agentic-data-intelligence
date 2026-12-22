"""Shared, fail-closed SQL policy for controlled SQLite snapshots."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from threading import Event
from time import monotonic, perf_counter

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel, ParseError

from .data import connect, schema

ROW_LIMIT = 250
RESPONSE_BYTES = 256_000
SAFE_FUNCTIONS = frozenset("""
abs avg cast ceil ceiling char coalesce concat concat_ws count current_date current_time current_timestamp
date datetime dense_rank first_value floor glob group_concat hex ifnull iif instr julianday lag last_value
lead length like lower ltrim max min mod nullif printf rank replace round row_number rtrim strftime
substr substring sum time total trim typeof unicode unixepoch upper
""".split())
BLOCKED_NODES = frozenset("""
alter analyze attach cache command copy create delete detach drop execute grant insert into load merge
pragma rollback set transaction truncate truncate_table update use vacuum
""".split())


class QueryError(Exception):
    def __init__(self, code: str, message: str, repairable: bool = False):
        super().__init__(message)
        self.code = code
        self.repairable = repairable


def parse(sql: str, allowed: set[str]) -> set[str]:
    if not sql.strip() or len(sql) > 12_000:
        raise QueryError("query_size", "SQL must contain between 1 and 12,000 characters.")
    try:
        statements = [node for node in sqlglot.parse(sql, read="sqlite", error_level=ErrorLevel.RAISE)
                      if node is not None and not isinstance(node, exp.Semicolon)]
    except (ParseError, RecursionError) as exc:
        raise QueryError("syntax", "SQLite SQL could not be parsed.", True) from exc
    if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.SetOperation)):
        raise QueryError("read_only", "Submit one read-only SELECT statement.")
    query = statements[0]
    nodes = list(query.walk())
    if len(nodes) > 500 or sum(isinstance(node, exp.Join) for node in nodes) > 10:
        raise QueryError("complexity", "Query exceeds the complexity budget.")
    ctes = {item.alias_or_name.casefold() for item in query.find_all(exp.CTE)}
    for node in nodes:
        if node.key in BLOCKED_NODES or isinstance(node, exp.With) and node.args.get("recursive"):
            raise QueryError("read_only", "This query contains a prohibited operation.")
        if isinstance(node, exp.Table):
            if node.db or node.catalog or not isinstance(node.this, exp.Identifier):
                raise QueryError("table_policy", "Only unqualified snapshot tables and CTEs are supported.")
            name = node.name.casefold()
            if name.startswith(("sqlite_", "pragma_")):
                raise QueryError("table_policy", "System objects are outside the snapshot boundary.")
            if name not in allowed and name not in ctes:
                raise QueryError("unknown_table", f"Table {node.name!r} is absent from this snapshot.", True)
        if isinstance(node, exp.Anonymous) and node.name.casefold() not in SAFE_FUNCTIONS:
            raise QueryError("function_policy", "This function is outside the analytical allowlist.")
    return ctes


def configure(db: sqlite3.Connection, allowed: set[str], deadline: float, cancel: Event | None,
              ctes: set[str] | frozenset[str] = frozenset()) -> None:
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, RESPONSE_BYTES)
    db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 16_000)
    db.setlimit(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT, 12)
    db.set_progress_handler(lambda: int(monotonic() >= deadline or bool(cancel and cancel.is_set())), 1000)

    def authorize(action: int, first: str | None, second: str | None, name: str | None, origin: str | None) -> int:
        if origin is None or origin.casefold() in ctes:
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if (action == sqlite3.SQLITE_READ and (name == "main" or name is None and second == "")
                    and (first or "").casefold() in allowed):
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and (second or "").casefold() in SAFE_FUNCTIONS:
                return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    db.set_authorizer(authorize)


def classify(exc: sqlite3.Error) -> QueryError:
    message = str(exc)
    code = getattr(exc, "sqlite_errorcode", None)
    if code == sqlite3.SQLITE_INTERRUPT:
        return QueryError("interrupted", "Execution timed out or was cancelled.")
    if code in {sqlite3.SQLITE_AUTH, sqlite3.SQLITE_READONLY} or any(
        word in message for word in ("prohibited", "not authorized")
    ):
        return QueryError("authorization", "SQLite denied an unauthorized operation.")
    if code == sqlite3.SQLITE_ERROR:
        return QueryError("sqlite_error", message, True)
    return QueryError("execution_error", message)


def run(dataset: str, sql: str, *, explain: bool = False, cancel: Event | None = None,
        timeout: float = 1.5) -> dict:
    started = perf_counter()
    allowed = set(schema(dataset)["tables"])
    ctes = parse(sql, allowed)
    statement = sql.strip().rstrip(";").rstrip()
    # Use a bounded cursor instead of wrapping the statement, preserving SQLite's
    # result names and top-level ordering.
    try:
        with closing(connect(dataset)) as db:
            configure(db, allowed, monotonic() + timeout, cancel, ctes)
            db.text_factory = lambda value: value.decode("utf-8", errors="replace")
            if cancel and cancel.is_set():
                raise QueryError("interrupted", "Execution was cancelled.")
            cursor = db.execute(f"EXPLAIN QUERY PLAN {statement}" if explain else statement)
            if explain:
                return {"valid": True, "dialect": "sqlite"}
            columns = [column[0] for column in cursor.description]
            rows = []
            consumed = len(json.dumps(columns, ensure_ascii=True))
            truncated = False
            for row in cursor:
                serialized = [value.hex() if isinstance(value, bytes) else value for value in row]
                size = len(json.dumps(serialized, ensure_ascii=True, allow_nan=False)) + 2
                if len(rows) == ROW_LIMIT or consumed + size > RESPONSE_BYTES:
                    truncated = True
                    break
                consumed += size
                rows.append(serialized)
            types = [[kind for kind in ("int", "float", "str") if any(type(row[i]).__name__ == kind for row in rows)]
                     for i in range(len(columns))]
            return {"columns": columns, "types": types, "rows": rows, "truncated": truncated,
                    "executed_sql": statement, "elapsed_ms": round((perf_counter() - started) * 1000, 2)}
    except sqlite3.Error as exc:
        raise classify(exc) from exc
    except ValueError as exc:
        raise QueryError("result_encoding", "Query produced a non-finite or unencodable result.") from exc
