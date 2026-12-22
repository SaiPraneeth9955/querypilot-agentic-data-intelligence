# Release verification

| Area | Observed evidence |
| --- | --- |
| Snapshots and SQL | 67 Python tests passed in a fresh locked environment. They cover all 36 executable reference queries, SQLite read-only enforcement, scoped access, prohibited statements, output limits and timeout/cancellation. |
| AI workflow | Real Qwen2.5-Coder and Qwen3 inference, Nomic embedding retrieval, inspectable SQL decisions and genuine bounded repair. [Evaluation report](evaluation.md) |
| Results and follow-ups | Fixture browser flows exercise dataset switching, a branch from a completed question, correction, unsafe-query rejection, evidence save, result inspection and CSV export. API integration also verifies JSON and Markdown exports. |
| MCP | Claude Desktop executed a validated Commerce query and saved its evidence. An independent MCP client retrieved the record, and a direct SQLite read confirmed the result. The registered launch command exposes nine tools and preserves the existing Concord configuration. [Execution evidence](#claude-desktop-execution) |
| Frontend | Ruff, ESLint and the production TypeScript/Vite build passed. Live Chrome capture shows local model generation, read-only validation, execution, an actual line chart, a blocked write and recorded evaluation cases. |
| Accessibility | axe and keyboard checks across query results, schema, lab and narrow studio states. No screen-reader session or WCAG conformance audit. |
| Reproducibility | Fresh Python 3.12 environment from uv.lock and isolated npm ci from package-lock.json. Python and npm advisory audits reported zero known vulnerabilities. |
| Container | Local Docker build and fixture-mode HTTP smoke test passed. The container served the SPA and returned 24 SQLite result rows. The Docker-to-host Ollama connection was not included in the smoke test. |
| CI and publication | GitHub Actions runs on pushes and pull requests. [Hosted workflow runs](https://github.com/SaiPraneeth9955/querypilot-agentic-data-intelligence/actions) |

## Claude Desktop execution

The Claude Desktop run created local evidence `a2ca9e4f4e69494d9760df60b7ae5e8d` for the synthetic Commerce snapshot `synthetic-v1`. The stored snapshot SHA-256 matched the database used in the independent check.

```sql
SELECT COUNT(*) AS paid_order_count FROM orders WHERE status = 'paid'
```

- **Validation** · The persisted attempt recorded `validated: true`. An independent `validate_sql` call returned `valid: true` for the exact stored SQL.
- **Execution** · The record marked the query executed and complete, reported 2.43 ms, and stored one untruncated integer result, `121`. An independent read-only query grouped all orders by status and also returned 121 paid orders.
- **Persistence and retrieval** · The local evidence store recorded the MCP provider and `saved: true`. An independent stdio `get_query_evidence` call returned the same ID, result and saved status.

## Known limitations

- A model can return a syntactically valid query that answers the wrong question. The evaluation checks that distinction. The live application has no reference answers for ad hoc questions.
- Natural-language clarification remains model-dependent. Qwen3 often requested clarification on the sampled analytical questions. The fixed provider handles one live investigation per backend process, and cancellation cannot interrupt a model request that is already in flight.
- The project ships SQLite snapshots and a single local workspace. There is no PostgreSQL fixture, remote connection onboarding, authentication, or tenant isolation. The built-in browser interface has no arbitrary SQL submission surface. Claude MCP can submit SQL through the same guard.
- The included benchmark covers only a small held-out subset. The full 36-question held-out benchmark is reproducible but was not run. No Spider results are claimed.
- The desktop capture uses real browser actions. Headless Chrome 159 reported 59.9 ms to DOMContentLoaded and 60.5 ms to load in a single local production preview navigation. There is no profiling comparison or measured memory-scaling curve. [Navigation sample](media/navigation.json)

## Troubleshooting

- **Provider offline**. Run `ollama list` and start `ollama serve` if the local API is stopped. Check the app's provider status and the Ollama server log when HTTP errors persist. Failed cases remain visible in the checkpoint. Rerunning the same experiment skips completed non-provider-error jobs.
- **No model installed**. Confirm the exact tags in the README. Fixture mode is available for UI testing and is labeled.
- **Backend not reachable**. Confirm Uvicorn is listening on loopback port 8000. The Vite development and preview servers proxy API traffic there.
- **No evaluation rows**. The checked-in evidence is read from `docs/evidence`. Resume a local benchmark to add current runs.
- **Claude reports disconnected**. Check that the command points to the repository's Python environment, `PYTHONPATH` resolves the project and `QP_DATA` matches the web instance. [MCP guide](claude-desktop.md)

## Interview-ready résumé bullets

- Built QueryPilot, a local text-to-SQL workbench spanning three relational schemas, with schema retrieval, structured Ollama generation and inspectable SQL revisions.
- Integrated Claude Desktop through nine MCP tools and verified an in-app read-only query from SQL validation through execution, saved evidence retrieval and an independent SQLite cross-check.
- Compared three generation policies on two local Qwen models across synthetic schemas. A dedicated repair prompt recovered 4 of 6 injected SQL faults, up from 0 of 6 with the general prompt.
