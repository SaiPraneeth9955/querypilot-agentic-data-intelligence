# Architecture and decisions

```mermaid
flowchart LR
    React["React workbench"] --> API["FastAPI job API"]
    API --> Flow["Bounded investigation"]
    Flow --> Schema["SQLite introspection and glossary"]
    Flow --> Ollama["Ollama generation and embeddings"]
    Flow --> Guard["SQLGlot policy and SQLite authorizer"]
    Claude["Claude Desktop via MCP stdio"] --> Guard
    Guard --> Snapshots["Read-only synthetic snapshots"]
    Flow --> Evidence["Evidence database"]
    Claude --> Evidence
    Eval["Frozen evaluation cases"] --> Flow
    Eval --> Comparison["Reference answer comparison"]
    Comparison --> Lab["Evaluation Lab"]
```

```mermaid
flowchart TD
    Q["Question and same-snapshot prior state"] --> R["Retrieve ranked schema"]
    R --> G["Generate structured intent and SQL"]
    G --> D{"Model decision"}
    D -->|Clarify or reject| T["Persist outcome"]
    D -->|Query| V["Independent SQL validation"]
    V -->|Allowed| E["Restricted read"]
    V -->|Prohibited| T
    V -->|Eligible error| C{"Attempts remain?"}
    E -->|Eligible error| C
    C -->|Yes| P["Add actual error and full schema"]
    P --> V2["Generate a corrected candidate"]
    V2 --> V
    C -->|No| T
    E -->|Rows| S["Calculate and verify report facts from returned rows"]
    S --> T
```

## Data and retrieval

Snapshot initialization enables foreign keys while seeding. Each domain has realistic entity relationships, dated records, category distributions, numerical measures and optional fields where appropriate. Commerce represents cancelled orders and item-level refunds. Subscriptions distinguishes unpaid invoices and ended subscriptions. Operations distinguishes open shipments and late deliveries.

Schema introspection reads declared columns, keys, relationships, nullability and indexes from SQLite. Each query records the snapshot hash. Retrieval scores identifier overlap and glossary terms, then combines those scores with Nomic embedding similarity. Ranked tables get priority before foreign-key neighbors fill the remaining context budget. An embedding service failure falls back to lexical retrieval and records the degradation. The MCP retrieval tool uses lexical retrieval with graph expansion and needs no local generation model.

## Agent and evidence

A typed, provider-independent Python workflow uses at most three generation attempts. An independent SQLite prepare step resolves columns and functions before execution. Repair starts from an actual validation or execution error. A dedicated SQL-only repair prompt reduces ambiguity in the repair contract. Every new candidate re-enters the same boundary. Repeated candidates and policy-denied operations terminate.

A custom loop keeps the conditional workflow small. The evidence product is the persisted stage trace, model settings, prompt versions, SQL revisions, retrieved schema, and bounded typed rows. Graph orchestration would be a reasonable evolution if the workflow gains durable intermediate state. SQLite and explicit Python modules are sufficient for the current graph.

Follow-ups retrieve structured prior state from a selected evidence ID scoped to the same dataset hash. The prior contains the previous question, intent, executed SQL and result column names. It does not include a conversation dump or full result rows. The intent and concrete SQL carry prior filters and metrics. Assumptions are shown for review. The current application does not implement a separate user-approved assumptions record.

## Interface

The workbench uses a persistent navigation rail and an inspection pane for schema context, with results in the larger pane. A single full-width workspace would fit wider tables but would hide dataset context during composition. On narrow screens the rail and context reflow, and data tables scroll within named regions.

The design uses a subdued green palette, system typography and monospace identifiers. The SQL and evidence panes follow the split between schema reference and query in [Metabase's SQL editor](https://www.metabase.com/docs/latest/questions/native-editor/writing-sql). The inspectable source query and downloadable result are also established workflows in [Datasette](https://docs.datasette.io/en/stable/sql_queries.html). QueryPilot uses its own visual design and navigation. Motion is limited to pending feedback and respects reduced-motion preferences.

Chart selection is deterministic. A single numerical result becomes a KPI, dates plus a measure become a line chart, categories plus a measure become bars, and two numeric columns permit a scatter plot. Other results use the table. Numerical summaries describe returned rows, including the visible truncation flag when relevant.

## API contract

| Endpoint | Behavior |
| --- | --- |
| `GET /api/health` and `GET /api/provider` | Application health and model availability |
| `GET /api/datasets` and `GET /api/datasets/{dataset}` | Authorized snapshot catalog and schema |
| `POST /api/ask` | Start one bounded asynchronous investigation and return its evidence ID |
| `GET /api/evidence/{id}` | Poll pending work or retrieve the persisted result |
| `POST /api/evidence/{id}/cancel` | Request cancellation |
| `POST /api/evidence/{id}/save` | Mark evidence as saved |
| `GET /api/evidence/{id}/export/{kind}` | Download CSV, JSON or Markdown |
| `GET /api/history` | Recent persisted questions |
| `GET /api/evaluation` | Metrics, per-case comparisons and controlled repair evidence |

OpenAPI, request constraints and response schemas are available at `/docs` and `/openapi.json`. Evidence is local to one workspace.
