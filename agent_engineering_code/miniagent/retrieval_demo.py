"""Chapter 6: compare one-shot retrieval with search inside the loop."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .core import Reply, Result, Tool, run
from .models import ScriptedModel, call

CORPUS = Path(__file__).resolve().parent.parent / "examples/api_docs/passages.json"
QUESTION = "Does our API support batch requests, and with what limits?"
RELEVANT = {"v2-overview", "v2-count", "v2-payload"}

# The expected claims and their sources are labels for the toy evaluation.
EXPECTED = {
    "supported": {"value": True, "source": "v2-overview"},
    "operations": {"value": 50, "source": "v2-count"},
    "bytes": {"value": 1048576, "source": "v2-payload"},
}


@dataclass(frozen=True)
class Passage:
    id: str
    version: str
    section: str
    audience: str
    text: str


def load_passages() -> list[Passage]:
    return [Passage(**row) for row in json.loads(CORPUS.read_text(encoding="utf-8"))]


def terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def search(passages: list[Passage], query: str, *, version="v2",
           audience="public", top_k=1) -> list[Passage]:
    """Simple term overlap. The caller controls the version and access scope."""
    query_terms = terms(query)
    ranked = []
    for passage in passages:
        if passage.version != version or passage.audience not in {"public", audience}:
            continue
        score = len(query_terms & terms(passage.text))
        if score:
            ranked.append((score, passage))
    ranked.sort(key=lambda pair: (-pair[0], pair[1].id))
    return [passage for _, passage in ranked[:top_k]]


def read_claims(passages: list[Passage]) -> dict:
    """Fixture-specific reader. Each claim carries the ID of its own evidence."""
    claims = {}
    for passage in passages:
        if "The v2 API supports batch requests." in passage.text:
            claims["supported"] = {"value": True, "source": passage.id}
        for name, pattern in (
            ("operations", r"The maximum is (\d+) operations per batch\."),
            ("bytes", r"The serialized payload limit is (\d+) bytes per batch\."),
        ):
            match = re.search(pattern, passage.text)
            if match:
                claims[name] = {"value": int(match[1]), "source": passage.id}
    return claims


def agentic_retrieval(passages: list[Passage]) -> Result:
    def search_docs(query: str) -> str:
        return json.dumps([asdict(p) for p in search(passages, query)])

    def next_reply(messages: list[dict]) -> Reply:
        observations = [m for m in messages if m["role"] == "tool"]
        evidence = retrieved(messages)
        opened = {p.id for p in evidence}
        queries = [(QUESTION, None), ("maximum operations per batch", "v2-overview"),
                   ("serialized payload bytes", "v2-count")]
        i = len(observations)
        if i < len(queries):
            query, prerequisite = queries[i]
            if prerequisite is None or prerequisite in opened:
                return call("search_docs", i, query=query)
        return Reply(json.dumps(read_claims(evidence)))

    tool = Tool("search_docs", "Search the public v2 API documentation.",
                {"query": {"type": "string"}}, search_docs)
    return run(QUESTION, ScriptedModel(next_reply), [tool], max_steps=4)


def retrieved(messages: list[dict]) -> list[Passage]:
    return [Passage(**row) for m in messages
            if m["role"] == "tool" and not m["is_error"]
            for row in json.loads(m["content"])]


def score_retrieval(evidence: list[Passage]) -> tuple[float, float]:
    ids = {p.id for p in evidence}
    ranks = [i for i, p in enumerate(evidence, 1) if p.id in RELEVANT]
    return len(ids & RELEVANT) / len(RELEVANT), 1 / ranks[0] if ranks else 0.0


def grade_answer(claims: dict, evidence: list[Passage]) -> bool:
    # Check each structured claim against the retrieved passages and the oracle.
    return claims == EXPECTED and claims == read_claims(evidence)


def report(label: str, evidence: list[Passage], claims: dict) -> None:
    recall, reciprocal_rank = score_retrieval(evidence)
    print(label)
    for passage in evidence:
        print(f"  [{passage.id}] {passage.version}, {passage.section}")
    for name in EXPECTED:
        claim = claims.get(name)
        detail = f"{claim['value']} [{claim['source']}]" if claim else "unverified"
        print(f"  {name}: {detail}")
    print(f"  recall of required evidence: {recall:.3f}; first relevant RR: {reciprocal_rank:.3f}")
    print(f"  complete, grounded answer: {grade_answer(claims, evidence)}")


def main() -> None:
    passages = load_passages()
    fixed = search(passages, QUESTION)
    report("Fixed retrieval (top 1)", fixed, read_claims(fixed))
    result = agentic_retrieval(passages)
    if result.status != "answered" or result.answer is None:
        raise RuntimeError(f"Retrieval run ended with {result.status}")
    report("Agentic retrieval (at most 3 searches)", retrieved(result.messages),
           json.loads(result.answer))


if __name__ == "__main__":
    main()
