# QueryPilot

QueryPilot is a local data workbench for asking analytical questions against relational snapshots. It retrieves schema context, asks Ollama for structured SQLite, applies independent validation, executes eligible reads, and stores the SQL, results and decision history behind each answer.

![QueryPilot displaying an actual monthly gross-sales investigation](docs/media/studio.png)

## Quick start

Install Git, Node.js 24, uv, Python 3.12 and Ollama. Use the two installed local generation models and the Nomic embedding model. `ollama list` should show `qwen2.5-coder:3b`, `qwen3:4b` and `nomic-embed-text`. Start `ollama serve` in a separate terminal if it is offline.

```powershell
uv sync --locked --python 3.12
npm ci
```

In the API terminal:

```powershell
uv run --locked uvicorn querypilot.app:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
npm run dev
```

Open [Investigation Studio](http://127.0.0.1:5173) or the [API reference](http://127.0.0.1:8000/docs). Use the on-screen Commerce question to generate a monthly time series, then open Query inspector to see the exact SQL and retrieved schema. Exports are available in CSV, JSON and Markdown. Keep the browser and API on loopback.

The API creates the snapshots on startup. `QP_DATA` sets the evidence and snapshot directory. `QP_OLLAMA_URL` overrides the default loopback Ollama endpoint. Setting `QP_FIXTURE=1` explicitly switches to the labeled test provider. Model failures remain visible in Ollama mode.

## Synthetic snapshots

| Snapshot | Tables | Example |
| --- | --- | --- |
| Commerce | Customers, products, orders, order items, refunds | Monthly gross sales and item-level refunds |
| Subscriptions | Accounts, plans, subscriptions, invoices, usage events | Collected revenue and active subscriptions |
| Operations | Warehouses, suppliers, shipments, inventory, delivery events | Late delivery and inventory on hand |

All snapshots have five tables, declared keys and deterministic data. Money values use whole synthetic currency units. Dates are ISO strings. Glossary rules are available in the schema UI and MCP tools. [Architecture and engineering decisions](docs/architecture.md)

## Evaluation Lab

The authored suite contains 42 cases over three databases, with six development cases and 36 held-out cases. Recorded comparisons include a three-case pilot and seven held-out cases per model and policy. The lab loads committed results on a fresh checkout and adds local checkpoint results after benchmarking.

```powershell
uv run --locked python -m querypilot.evaluation --suite pilot
uv run --locked python -m querypilot.evaluation --suite small
uv run --locked python -m benchmarks.repair --output .qp-data/local-repair.jsonl
```

See the [evaluation report](docs/evaluation.md) for reference-result semantics, accuracy, latency, repair results and experiment limitations.

## Verification

```powershell
uv run --locked ruff check querypilot benchmarks tests
uv run --locked python -m pytest -q
npm run lint
npm run build
npx playwright install chromium
npm run test:e2e
```

Set `QP_BROWSER=chrome` for Playwright to use an installed Chrome channel. Browser tests start an explicitly marked fixture provider. The optional live showcase uses the installed Ollama models and `npx playwright install ffmpeg` for video capture. [QA and release evidence](docs/release.md)

Docker uses a non-root API container and a local data volume:

```powershell
docker build -t querypilot:local .
docker run --rm -p 127.0.0.1:8000:8000 -v querypilot-local:/app/data querypilot:local
```

Docker resolves Ollama through `host.docker.internal`, which needs to be reachable from the container. Use `-e QP_FIXTURE=1` for a container smoke test without inference, or configure `QP_OLLAMA_URL` to a trusted reachable Ollama instance. [Security model](docs/security.md)

- [Live demo recording](docs/media/querypilot-demo.webm)
- [Query inspector screenshot](docs/media/inspector.png)
- [Evaluation Lab screenshot](docs/media/evaluation.png)
- [Mobile screenshot](docs/media/mobile.png)
- [Claude Desktop and MCP setup](docs/claude-desktop.md)

Claude Desktop executed a validated read-only query through QueryPilot MCP and saved the evidence. The result was **121 paid orders** in the synthetic Commerce snapshot. An independent MCP lookup retrieved the saved record, and a separate read-only SQLite query confirmed the count. [Claude Desktop verification](docs/release.md#claude-desktop-execution)

[GitHub Actions](https://github.com/SaiPraneeth9955/querypilot-agentic-data-intelligence/actions)
