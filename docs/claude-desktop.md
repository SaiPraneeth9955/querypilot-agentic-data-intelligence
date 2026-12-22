# Claude Desktop

Install the locked Python environment and generate the snapshots by starting the API or MCP server once. QueryPilot and Claude share evidence when both use the same `QP_DATA` directory.

Close and restart Claude Desktop after adding this entry under the existing `mcpServers` object in its configuration. Keep the other entries. Back up the configuration before editing.

```json
{
  "command": "C:/path/to/querypilot/.venv/Scripts/python.exe",
  "args": ["-m", "querypilot.mcp_server"],
  "env": {
    "QP_DATA": "C:/path/to/querypilot/.qp-data",
    "PYTHONPATH": "C:/path/to/querypilot"
  }
}
```

Name the entry `querypilot`. On Unix, use `.venv/bin/python`. Keep the resolved local configuration outside Git.

To verify the integration in Claude Desktop, ask:

> Using the QueryPilot local MCP tools, list the datasets and inspect the Commerce schema. Write a read-only SQLite query that counts paid orders. Call `validate_sql` first and execute the SQL with `execute_readonly_query` only if validation passes. Save the returned evidence with `save_investigation`, then retrieve it with `get_query_evidence`. Report the exact SQL, count, evidence ID, and saved status from the tools.

Check that Claude invokes the validation and execution tools and that the same evidence ID opens from Activity or `GET /api/evidence/{id}`. Claude may display its own tool permission prompt.

The local Claude Desktop configuration was merged and read back with Concord and existing settings intact. The exact registered launch command passed independent stdio initialization, listed all nine tools and returned the dataset inventory. Claude Desktop subsequently executed and saved a read-only Commerce query. An independent MCP client retrieved that same evidence, and a direct SQLite count confirmed its result. The automated integration test also verifies mutation rejection, argument validation and shared evidence through FastAPI. [Claude Desktop verification](release.md#claude-desktop-execution)
