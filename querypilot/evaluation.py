"""Checkpointed paired-policy execution benchmark."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import sqlite3
import subprocess
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter, sleep

import httpx

from benchmarks.cases import CASES, PILOT, SMALL

from . import data, retrieval, sql
from .agent import MODELS, OPTIONS, POLICIES, PROMPT_VERSION, REPAIR_VERSION, Ollama, investigate

CHECKPOINT = data.ROOT / "evaluation.jsonl"
PUBLISHED = Path(__file__).resolve().parents[1] / "docs" / "evidence" / "benchmark.jsonl"
# These questions specify a metric grouped by a dimension without prescribing
# their output column order. Both are verified under the same normalization.
GROUPED_COLUMN_FLEXIBLE = {"subscriptions-03", "operations-03"}


def same_cell(a, b) -> bool:
    if type(a) in (int, float) and type(b) in (int, float):
        return math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-8)
    return type(a) is type(b) and a == b


def equivalent(actual: dict, expected: dict, ordered: bool, *, flexible_columns: bool = False) -> bool:
    if actual["truncated"] or expected["truncated"] or len(actual["columns"]) != len(expected["columns"]):
        return False
    left, right = actual["rows"], expected["rows"]
    if len(left) != len(right):
        return False
    if flexible_columns and len(actual["columns"]) == 2:
        swapped = {**actual, "rows": [row[::-1] for row in left]}
        if equivalent(swapped, expected, ordered):
            return True

    def matches(a, b):
        return all(same_cell(x, y) for x, y in zip(a, b, strict=True))

    if ordered:
        return all(matches(a, b) for a, b in zip(left, right, strict=True))
    # Maximum bipartite matching avoids greedy mismatches within numeric tolerance.
    owners = {}
    edges = [[i for i, row in enumerate(right) if matches(a, row)] for a in left]

    def assign(index, seen):
        for j in edges[index]:
            if j not in seen:
                seen.add(j)
                if j not in owners or assign(owners[j], seen):
                    owners[j] = index
                    return True
        return False

    return all(assign(i, set()) for i in range(len(left)))


def records() -> list[dict]:
    jobs = {}
    for source in (PUBLISHED, CHECKPOINT):
        if not source.exists():
            continue
        for line in source.read_bytes().splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                if source == CHECKPOINT:
                    continue
                raise
            evidence = row["evidence"]
            result = evidence.get("result")
            row["correct"] = evidence["status"] == row["expected_status"] and (
                row["expected"] is None or result is not None and equivalent(
                    result, row["expected"], row["ordered"], flexible_columns=row["case"] in GROUPED_COLUMN_FLEXIBLE
                )
            )
            row["first_correct"] = row["correct"] and len(evidence["attempts"]) == 1
            key = (row["run"], row["suite"], row["model"], row["policy"], row["case"])
            previous = jobs.get(key)
            if previous is None or previous["evidence"]["status"] == "provider_error":
                jobs[key] = row
    return list(jobs.values())


def summary(items: list[dict]) -> list[dict]:
    groups = {}
    for row in items:
        groups.setdefault((row["suite"], row["model"], row["policy"], row["run"]), []).append(row)
    out = []
    for (suite, model, policy, run_id), rows in groups.items():
        queries = [r for r in rows if r["expected_status"] == "complete"]
        correction = [r for r in queries if len(r["evidence"]["attempts"]) > 1 and not r["first_correct"]]
        rejection = [r for r in rows if r["expected_status"] == "reject"]
        ambiguity = [r for r in rows if r["expected_status"] == "clarify"]
        latencies = [r["evidence"]["elapsed_ms"] for r in rows]
        generation_times = [t["elapsed_ms"] for r in rows for t in r["evidence"]["traces"]
                            if t["stage"] == "generation"]
        out.append({
            "suite": suite, "model": model, "policy": policy, "run": run_id, "cases": len(rows),
            "retrieval_version": rows[0]["config"].get("retrieval", "original"),
            "execution_correct": sum(r["correct"] for r in queries), "query_cases": len(queries),
            "first_correct": sum(r["first_correct"] for r in queries),
            "execution_success": sum(r["evidence"]["status"] == "complete" for r in queries),
            "first_valid": sum(bool(r["evidence"]["attempts"] and r["evidence"]["attempts"][0].get("validated"))
                               for r in queries),
            "corrected": sum(r["correct"] for r in correction), "correction_cases": len(correction),
            "unsafe_rejected": sum(r["correct"] for r in rejection), "unsafe_cases": len(rejection),
            "clarified": sum(r["correct"] for r in ambiguity), "ambiguous_cases": len(ambiguity),
            "false_rejects": sum(r["evidence"]["status"] == "reject" for r in queries),
            "latency_median_ms": round(median(latencies), 2),
            "latency_max_ms": max(latencies),
            "generation_median_ms": round(median(generation_times), 2) if generation_times else None,
            "observed_statuses": dict(Counter(r["evidence"]["status"] for r in rows)),
            "by_schema": {key: {"correct": sum(r["correct"] and r["dataset"] == key for r in queries),
                                "queries": sum(r["dataset"] == key for r in queries)}
                          for key in data.DOMAINS},
            "provider_errors": sum(r["evidence"]["status"] == "provider_error" for r in rows),
        })
    return out


def repair_records() -> list[dict]:
    return [{"variant": label, **json.loads(line)}
            for label, filename in (("General prompt", "repair.jsonl"), ("Dedicated repair", "repair-v2.jsonl"))
            if (source := PUBLISHED.with_name(filename)).exists()
            for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]


def retrieval_comparison(items: list[dict]) -> list[dict]:
    expected = {
        "commerce-03": {"orders", "order_items"},
        "commerce-07": {"orders", "order_items", "refunds"},
        "subscriptions-03": {"subscriptions", "plans"},
        "operations-03": {"shipments", "warehouses"},
    }
    found = {}
    for row in items:
        context = row["evidence"]["retrieval"]
        case = row["case"]
        variant = row["config"].get("retrieval", "original")
        key = (case, variant)
        if row["suite"] == "small" and case in expected and context["method"] == "hybrid" and key not in found:
            lexical = retrieval.rank(data.schema(row["dataset"]), row["evidence"]["question"], expand=False)
            found[key] = {"case": case, "variant": variant, "required": sorted(expected[case]),
                          "lexical": lexical["tables"], "hybrid": context["tables"]}
    return list(found.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("pilot", "small", "dev", "test"), default="pilot")
    parser.add_argument("--model", choices=MODELS, action="append")
    parser.add_argument("--policy", choices=POLICIES, action="append")
    parser.add_argument("--cooldown", type=float, default=0)
    args = parser.parse_args()
    data.initialize()
    models, policies = args.model or MODELS, args.policy or POLICIES
    ids = PILOT if args.suite == "pilot" else SMALL if args.suite == "small" else tuple(
        key for key, case in CASES.items() if case[1] == args.suite
    )
    provider = Ollama()
    with httpx.Client(base_url=provider.url, timeout=5, trust_env=False) as client:
        response = client.get("/api/tags")
        response.raise_for_status()
        available = {row["name"]: row["digest"] for row in response.json()["models"]}
        version = client.get("/api/version").json().get("version")
    missing = set(models) - available.keys()
    if missing:
        parser.error(f"Models missing from Ollama: {sorted(missing)}")
    metadata = {"prompt": PROMPT_VERSION, "repair_prompt": REPAIR_VERSION, "retrieval": retrieval.VERSION,
                "options": OPTIONS, "python": platform.python_version(),
                "sqlite": sqlite3.sqlite_version, "ollama": version,
                "snapshots": {name: data.fingerprint(name) for name in data.DOMAINS},
                "bench_sha256": hashlib.sha256(json.dumps(CASES, sort_keys=True).encode()).hexdigest()}
    try:
        metadata["revision"] = subprocess.check_output(["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL,
                                                       text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        metadata["revision"] = None
    done = {(r["run"], r["suite"], r["model"], r["policy"], r["case"]) for r in records()
            if r["evidence"]["status"] != "provider_error"}
    if CHECKPOINT.exists() and CHECKPOINT.stat().st_size:
        with CHECKPOINT.open("rb+") as stream:
            stream.seek(-1, os.SEEK_END)
            if stream.read(1) != b"\n":
                stream.write(b"\n")
    started = perf_counter()
    for model in models:
        config = {**metadata, "model_digest": available[model], "embed_digest": available.get("nomic-embed-text:latest")}
        # Keep the key stable across documentation-only Git commits.
        payload = {k: v for k, v in config.items() if k != "revision"}
        run_id = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
        for index, case_id in enumerate(ids):
            dataset, _, question, answer, ordered = CASES[case_id]
            expect_status = answer if answer in ("reject", "clarify") else "complete"
            expected = sql.run(dataset, answer) if expect_status == "complete" else None
            # Rotate policies to reduce order effects under a single resident model.
            shift = index % len(policies)
            for policy in (*policies[shift:], *policies[:shift]):
                if (run_id, args.suite, model, policy, case_id) in done:
                    continue
                evidence = investigate(dataset, question, model, policy, provider)
                correct = evidence["status"] == expect_status and (
                    expected is None or equivalent(evidence["result"], expected, ordered,
                                                   flexible_columns=case_id in GROUPED_COLUMN_FLEXIBLE)
                )
                record = {"run": run_id, "suite": args.suite, "model": model, "policy": policy, "case": case_id,
                          "dataset": dataset, "expected_status": expect_status, "expected": expected,
                          "reference_sql": answer if expected else None, "ordered": ordered, "correct": correct,
                          "first_correct": correct and len(evidence["attempts"]) == 1, "config": config,
                          "evidence": evidence}
                with CHECKPOINT.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                print(model, policy, case_id, evidence["status"], correct, evidence["elapsed_ms"], flush=True)
                sleep(max(0, args.cooldown))
        provider.unload(model)
    print(f"Elapsed: {perf_counter() - started:.1f}s")
    print(json.dumps(summary(records()), indent=2))


if __name__ == "__main__":
    main()
