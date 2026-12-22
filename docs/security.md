# Security model

QueryPilot is a single-user loopback workbench over the bundled synthetic snapshots. Its metadata database contains local question and result evidence and should be treated as user data.

| Threat | Enforced control |
| --- | --- |
| Model or MCP produces SQL that writes data | SQLGlot statement and AST policy, SQLite read-only URI, query-only mode and deny-by-default SQLite authorizer |
| Unauthorized table, file, or function access | Dataset enum and fixed filenames, schema table allowlist, deny-by-default authorizer and analytical function allowlist. Extension loading is not enabled. |
| Multiple statements or parser disagreement | SQLite prepares and runs one statement with its own independent authorization layer |
| Expensive reads and large outputs | SQL and AST complexity limits, SQLite progress interrupt, result row and byte caps, and one HTTP investigation at a time |
| Prompt injection in question or context | Provider receives JSON data boundaries and separate system instructions. SQL safety remains independent of the model's decision. |
| False numerical claims | Reports calculate minima, maxima and row counts from returned rows. Exports include the source SQL, snapshot identifier and truncation flag. |
| Browser cross-origin requests | Loopback host checks, explicit local origins, fetch-site checks and request length limits |
| Spreadsheet formula execution through CSV | Prefix dangerous leading formula characters in strings. Use JSON for typed rows and exact NULL semantics. |

The local filesystem and Ollama configuration are inside the trust boundary. A user who can replace snapshots or modify the application process has operating-system access to the data. There is no user authentication, tenant isolation, remote dataset onboarding or hardened deployment profile. Keep the web and API listeners on loopback. Do not publish the Docker port on a public interface.

Cancellation is cooperative. SQLite can interrupt active scans and the agent stops before further stages. The in-flight Ollama HTTP operation can finish or time out before a cancelled job settles. Keep the Ollama URL pointed at a trusted local service.

Automated tests assert policy denial at both the application and connection layers, query size and timeout enforcement, export behavior, and rejection of invalid MCP arguments. Test cases exercise only the bundled local snapshots.
