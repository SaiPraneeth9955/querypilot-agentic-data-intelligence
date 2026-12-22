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

> Use QueryPilot to inspect the Commerce schema, then validate and run a read-only SQL query that counts paid orders. Give me the result and evidence ID.

Check that Claude invokes the validation and execution tools and that the same evidence ID opens from Activity or `GET /api/evidence/{id}`. Claude may display its own tool permission prompt.

The automated integration test starts the actual stdio server with the official Python MCP client, executes the SQL, rejects a prohibited mutation, checks argument validation and reads the same evidence through FastAPI. A manual Claude Desktop interaction is pending.
