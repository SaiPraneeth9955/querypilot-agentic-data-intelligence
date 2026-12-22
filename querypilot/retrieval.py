"""Small, budgeted hybrid retriever with foreign-key expansion."""
from __future__ import annotations

import math
import re

VERSION = "protect-ranked-v2"

def words(value: str) -> set[str]:
    return {word.removesuffix("s") for word in re.findall(r"[a-z0-9]+", value.lower())}


def catalog(meta: dict) -> dict[str, str]:
    documents = {}
    for name, table in meta["tables"].items():
        columns = ", ".join(f"{c['name']} {c['type']}{' PK' if c['primary_key'] else ''}"
                            f"{' NULL' if c['nullable'] else ''}" for c in table["columns"])
        relations = ", ".join(f"{r['from']} -> {r['table']}.{r['to']}" for r in table["relationships"])
        documents[name] = f"{name}({columns})" + (f"; FK {relations}" if relations else "")
    return documents


def cosine(left: list[float], right: list[float]) -> float:
    norm = math.sqrt(sum(x*x for x in left) * sum(y*y for y in right))
    return sum(x*y for x, y in zip(left, right, strict=True)) / norm if norm else 0.0


def rank(meta: dict, question: str, vectors: list[list[float]] | None = None,
         *, limit: int = 4, expand: bool = True) -> dict:
    documents = catalog(meta)
    terms = words(question)
    glossary = {term: definition for term, definition in meta["glossary"].items()
                if words(term) & terms}
    expanded = terms | words(" ".join(glossary.values()))
    scores = {}
    for i, (name, document) in enumerate(documents.items(), 1):
        score = 2 * len(words(name) & terms) + len(words(document) & expanded)
        if name.casefold() in question.casefold().split():
            score += 5
        if vectors:
            score += max(0, cosine(vectors[0], vectors[i])) * 5
        scores[name] = score
    ordered = sorted(scores, key=lambda name: (-scores[name], name))
    # Reserve one slot for relationship expansion without displacing
    # higher-ranked tables needed for metrics such as net sales.
    selected = ordered[:max(1, limit - 1)] if expand else ordered[:limit]
    if expand:
        neighbors = set()
        for name in selected.copy():
            for edge in meta["tables"][name]["relationships"]:
                neighbors.add(edge["table"])
        selected.extend(name for name in ordered if name in neighbors and name not in selected)
    selected = list(dict.fromkeys(selected + ordered))[:limit]
    return {"tables": selected, "context": "\n".join(documents[name] for name in selected)[:3600],
            "glossary": glossary, "scores": scores, "method": "hybrid" if vectors else "lexical"}
