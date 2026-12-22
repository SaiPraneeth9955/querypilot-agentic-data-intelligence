"""Claude Desktop stdio MCP tools."""
from __future__ import annotations

from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from . import data, retrieval, sql, store
from .agent import report
from .evaluation import records, summary

mcp = FastMCP("QueryPilot")
Dataset = Literal["commerce", "subscriptions", "operations"]
SQL = Annotated[str, Field(min_length=1, max_length=12_000)]
EvidenceID = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]


@mcp.tool()
def list_datasets() -> list[dict]:
    """List authorized synthetic datasets."""
    return [{"id": key, "label": item[0], "synthetic": True} for key, item in data.DOMAINS.items()]


@mcp.tool()
def get_dataset_schema(dataset: Dataset) -> dict:
    """Inspect columns, keys and relationships for a controlled snapshot."""
    return data.schema(dataset)


@mcp.tool()
def get_business_glossary(dataset: Dataset) -> dict:
    """Get documented business definitions."""
    return data.DOMAINS[dataset][1]


@mcp.tool()
def retrieve_relevant_schema(dataset: Dataset, question: Annotated[str, Field(max_length=1200)]) -> dict:
    """Rank schema tables lexically and expand foreign-key neighbors."""
    return retrieval.rank(data.schema(dataset), question)


@mcp.tool(structured_output=True)
def validate_sql(dataset: Dataset, statement: SQL) -> dict[str, Any]:
    """Independently validate read-only SQLite without executing a result query."""
    try:
        return sql.run(dataset, statement, explain=True)
    except sql.QueryError as exc:
        return {"valid": False, "code": exc.code, "message": str(exc)}


@mcp.tool(structured_output=True)
def execute_readonly_query(dataset: Dataset, statement: SQL,
                           question: Annotated[str, Field(min_length=3, max_length=1200)]) -> dict[str, Any]:
    """Execute validated read-only SQLite and persist the returned evidence."""
    try:
        result = sql.run(dataset, statement)
    except sql.QueryError as exc:
        return {"status": "reject" if not exc.repairable else "failed", "code": exc.code, "message": str(exc)}
    return store.record({"dataset": dataset, "snapshot": data.fingerprint(dataset), "question": question,
                         "status": "complete", "provider": "mcp", "attempts": [
                             {"number": 1, "candidate": {"sql": statement}, "validated": True, "executed": True}],
                         "result": result, "report": report(result), "traces": []})


@mcp.tool()
def save_investigation(identity: EvidenceID) -> dict:
    """Mark persisted query evidence as saved."""
    return {"saved": store.save(identity)}


@mcp.tool()
def get_query_evidence(identity: EvidenceID) -> dict | None:
    """Retrieve the stored result from this local workbench."""
    return store.get(identity)


@mcp.tool()
def get_evaluation_summary() -> list[dict]:
    """Summarize completed local benchmark executions."""
    return summary(records())


def main():
    data.initialize()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
