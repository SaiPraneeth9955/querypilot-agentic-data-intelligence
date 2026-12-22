"""Local FastAPI workbench."""
from __future__ import annotations

import csv
import io
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Lock
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, store
from .agent import DEFAULT_MODEL, MODELS, Fixture, Ollama, investigate
from .evaluation import records, repair_records, retrieval_comparison, summary

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

Dataset = Literal["commerce", "subscriptions", "operations"]
Model = Literal["qwen2.5-coder:3b", "qwen3:4b"]


class Ask(BaseModel):
    dataset: Dataset
    question: str = Field(min_length=3, max_length=1200, pattern=r"\S")
    model: Model = DEFAULT_MODEL
    parent: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


@asynccontextmanager
async def lifespan(app: FastAPI):
    data.initialize()
    app.state.provider = Fixture() if os.environ.get("QP_FIXTURE") == "1" else Ollama()
    app.state.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="querypilot")
    app.state.jobs = {}
    app.state.lock = Lock()
    try:
        yield
    finally:
        for token in list(app.state.jobs.values()):
            token.set()
        app.state.pool.shutdown(cancel_futures=True)


app = FastAPI(title="QueryPilot", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def local_origin(request: Request, call_next):
    # Loopback local app. Protect writes against requests initiated by other origins.
    allowed = {"localhost", "127.0.0.1", "::1", "testserver"}
    origin = request.headers.get("origin")
    host = request.url.hostname
    same_origin = f"{request.url.scheme}://{request.url.netloc}"
    if host not in allowed or origin and origin != same_origin and origin not in {
        f"http://{name}:{port}" for name in ("localhost", "127.0.0.1") for port in (5173, 8000, 4173)
    }:
        return JSONResponse({"detail": "Use the local QueryPilot origin."}, status_code=403)
    if request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "Cross-site API requests are disabled."}, status_code=403)
    limit = request.headers.get("content-length", "")
    if limit and (not limit.isdecimal() or len(limit) > 6 or int(limit) > 8192):
        return JSONResponse({"detail": "Request body exceeds the local API limit."}, status_code=413)
    if request.method == "POST" and request.url.path == "/api/ask" and (
        not limit or request.headers.get("transfer-encoding")
    ):
        return JSONResponse({"detail": "A bounded Content-Length is required."}, status_code=411)
    return await call_next(request)


@app.get("/api/health")
def health(request: Request):
    return {"status": "ok", "provider": request.app.state.provider.name, "models": MODELS}


@app.get("/api/provider")
def provider_status(request: Request):
    provider = request.app.state.provider
    if provider.name == "fixture":
        return {"status": "fixture", "available": MODELS}
    try:
        response = httpx.get(provider.url + "/api/tags", timeout=3, trust_env=False)
        response.raise_for_status()
        available = [row["name"] for row in response.json()["models"]]
        return {"status": "connected", "available": available}
    except (httpx.HTTPError, ValueError, KeyError):
        return {"status": "offline", "available": []}


@app.get("/api/datasets")
def datasets():
    return [{"id": key, "label": value[0], "synthetic": True} for key, value in data.DOMAINS.items()]


@app.get("/api/datasets/{dataset}")
def get_schema(dataset: Dataset):
    return data.schema(dataset)


@app.get("/api/history")
def history(dataset: Dataset | None = None):
    return store.history(dataset)


@app.post("/api/ask", status_code=202)
def ask(body: Ask, request: Request):
    state = request.app.state
    try:
        prior = store.prior_state(body.parent, body.dataset)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    question = body.question.strip()
    if len(question) < 3:
        raise HTTPException(422, "Enter at least three characters.")
    identity, token = uuid4().hex, Event()
    with state.lock:
        if state.jobs:
            raise HTTPException(429, "One investigation is already running.")
        state.jobs[identity] = token

    def work():
        try:
            outcome = investigate(body.dataset, question, body.model, "agent", state.provider, prior=prior, cancel=token)
            store.record(outcome, body.parent, identity)
        except Exception:
            logging.getLogger("querypilot").exception("Investigation failed: %s", identity)
            store.record({"dataset": body.dataset, "question": question, "status": "failed",
                          "message": "Unexpected local processing error.", "attempts": [], "traces": []}, body.parent, identity)
        finally:
            with state.lock:
                state.jobs.pop(identity, None)

    state.pool.submit(work)
    return {"id": identity, "status": "running"}


@app.get("/api/evidence/{identity}")
def evidence(identity: str, request: Request):
    # Read pending status first so the transition to persisted evidence is atomic to callers.
    with request.app.state.lock:
        pending = identity in request.app.state.jobs
        cancelled = pending and request.app.state.jobs[identity].is_set()
    if pending:
        return {"id": identity, "status": "cancelling" if cancelled else "running"}
    item = store.get(identity)
    if item is None:
        raise HTTPException(404, "Evidence not found.")
    return item


@app.post("/api/evidence/{identity}/cancel")
def cancel(identity: str, request: Request):
    state = request.app.state
    with state.lock:
        token = state.jobs.get(identity)
        if token is not None:
            token.set()
            return {"status": "cancelling"}
    return evidence(identity, request)


@app.post("/api/evidence/{identity}/save")
def save(identity: str):
    if not store.save(identity):
        raise HTTPException(404, "Evidence not found.")
    return {"saved": True}


def csv_value(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@app.get("/api/evidence/{identity}/export/{kind}")
def export(identity: str, kind: Literal["json", "csv", "md"]):
    item = store.get(identity)
    if item is None:
        raise HTTPException(404, "Evidence not found.")
    headers = {"Content-Disposition": f'attachment; filename="querypilot-{item["id"]}.{kind}"'}
    if kind == "json":
        return JSONResponse(item, headers=headers)
    result = item.get("result")
    if result is None:
        raise HTTPException(409, "This investigation has no result rows.")
    if kind == "csv":
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        for row in (result["columns"], *result["rows"]):
            writer.writerow(map(csv_value, row))
        return Response(output.getvalue(), media_type="text/csv", headers=headers)
    lines = ["# QueryPilot evidence", "", item["question"], "", f"Dataset: {item['dataset']} (synthetic)",
             f"Snapshot: {item.get('snapshot', '')}", f"Rows returned: {len(result['rows'])}",
             f"Truncated: {result['truncated']}", "", "## Executed SQLite", "", "    " +
             result["executed_sql"].replace("\n", "\n    "), "", "## Returned rows", "", "    " +
             repr(result["columns"])]
    lines.extend("    " + repr(row) for row in result["rows"])
    return Response("\n".join(lines), media_type="text/markdown", headers=headers)


@app.get("/api/evaluation")
def evaluation():
    rows = records()
    return {"summary": summary(rows), "cases": rows[-300:], "repairs": repair_records(),
            "retrieval": retrieval_comparison(rows)}


if os.environ.get("QP_SERVE_WEB") == "1":
    app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "dist", html=True), name="web")
