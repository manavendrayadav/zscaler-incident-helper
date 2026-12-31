"""
Pure retrieval-quality metrics (no network, no models) used by scripts/eval_retrieval.py.

A "case" is a question plus the set of help-page URLs that should be retrieved for it.
Retrieval returns chunks, so several chunks can share one URL; metrics work on the
de-duplicated URL ranking.
"""

from dataclasses import dataclass


def dedupe_urls(urls: list[str]) -> list[str]:
    """Keep first occurrence of each URL, preserving rank order."""
    seen: set[str] = set()
    ranked = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            ranked.append(url)
    return ranked


def hit_at_k(retrieved: list[str], expected: set[str], k: int) -> float:
    """1.0 if any expected URL appears in the top-k URLs, else 0.0."""
    return 1.0 if expected & set(dedupe_urls(retrieved)[:k]) else 0.0


def recall_at_k(retrieved: list[str], expected: set[str], k: int) -> float:
    """Fraction of expected URLs found in the top-k URLs."""
    if not expected:
        return 0.0
    return len(expected & set(dedupe_urls(retrieved)[:k])) / len(expected)


def reciprocal_rank(retrieved: list[str], expected: set[str]) -> float:
    """1/rank of the first expected URL, 0.0 if none was retrieved."""
    for rank, url in enumerate(dedupe_urls(retrieved), start=1):
        if url in expected:
            return 1.0 / rank
    return 0.0


@dataclass
class EvalSummary:
    cases: int
    hit_at_k: float
    recall_at_k: float
    mrr: float

    def as_dict(self) -> dict:
        return {
            "cases": self.cases,
            "hit_at_k": round(self.hit_at_k, 4),
            "recall_at_k": round(self.recall_at_k, 4),
            "mrr": round(self.mrr, 4),
        }


def summarize(results: list[tuple[list[str], set[str]]], k: int) -> EvalSummary:
    """Average the metrics over (retrieved_urls, expected_urls) pairs."""
    n = len(results)
    if n == 0:
        return EvalSummary(0, 0.0, 0.0, 0.0)
    return EvalSummary(
        cases=n,
        hit_at_k=sum(hit_at_k(r, e, k) for r, e in results) / n,
        recall_at_k=sum(recall_at_k(r, e, k) for r, e in results) / n,
        mrr=sum(reciprocal_rank(r, e) for r, e in results) / n,
    )
