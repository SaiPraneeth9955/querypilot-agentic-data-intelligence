import asyncio
import os
import sys
from time import sleep

from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from querypilot import data
from querypilot.app import app


def test_http_investigation_and_exports(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "ROOT", tmp_path)
    monkeypatch.setenv("QP_FIXTURE", "1")
    with TestClient(app) as client:
        assert client.get("/api/health").json()["provider"] == "fixture"
        assert client.post("/api/ask", headers={"origin": "http://example.com"}, json={}).status_code == 403
        response = client.post("/api/ask", json={"dataset": "commerce", "question": "Show monthly gross sales"})
        assert response.status_code == 202
        identity = response.json()["id"]
        for _ in range(150):
            item = client.get(f"/api/evidence/{identity}").json()
            if item["status"] != "running":
                break
            sleep(.02)
        assert item["status"] == "complete"
        assert len(item["result"]["rows"]) > 10
        assert client.post(f"/api/evidence/{identity}/save").json()["saved"]
        assert client.get(f"/api/evidence/{identity}/export/csv").text.startswith("month,gross_sales")
        assert client.get(f"/api/evidence/{identity}/export/md").text.startswith("# QueryPilot evidence")
        assert client.get(f"/api/evidence/{identity}/export/json").json()["id"] == identity
        invalid = client.post("/api/ask", json={"dataset": "operations", "question": "Show totals", "parent": identity})
        assert invalid.status_code == 400


def test_mcp_stdio_and_shared_persistence(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "ROOT", tmp_path)

    async def exercise():
        args = StdioServerParameters(command=sys.executable, args=["-m", "querypilot.mcp_server"],
                                     env={**os.environ, "QP_DATA": str(tmp_path)})
        async with stdio_client(args) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert len(tools.tools) == 9
            call = await session.call_tool("execute_readonly_query", {
                "dataset": "commerce", "statement": "SELECT count(*) AS orders FROM orders",
                "question": "Count the orders",
            })
            assert not call.isError
            evidence = call.structuredContent
            assert evidence["result"]["rows"] == [[144]]
            denied = await session.call_tool("validate_sql", {"dataset": "commerce", "statement": "DELETE FROM orders"})
            assert not denied.structuredContent["valid"]
            invalid = await session.call_tool("get_dataset_schema", {"dataset": "unregistered"})
            assert invalid.isError
            return evidence["id"]

    identity = asyncio.run(exercise())
    with TestClient(app) as client:
        assert client.get(f"/api/evidence/{identity}").json()["provider"] == "mcp"
