"""
Retrieval evaluation — measure whether the right help pages come back for known questions.

Needs the Docker stack up and the knowledge base ingested (make up && make ingest).

Usage:
  python scripts/eval_retrieval.py                       # run eval/golden.jsonl at k=5
  python scripts/eval_retrieval.py --k 3 --min-hit 0.8   # exit 1 if Hit@k < 0.8
  python scripts/eval_retrieval.py --compare eval/results/<earlier>.json

Each run is saved to eval/results/ so a change (new reranker, new embeddings, new
chunking) can be compared against the previous run.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from rich.console import Console
from rich.table import Table

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import cfg  # noqa: E402
from rag.eval_metrics import dedupe_urls, hit_at_k, summarize  # noqa: E402

ROOT = Path(__file__).parent.parent
console = Console(highlight=False, emoji=False)


def load_cases(path: Path) -> list[dict]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--golden", type=Path, default=ROOT / "eval" / "golden.jsonl")
    ap.add_argument("--k", type=int, default=cfg.TOP_K)
    ap.add_argument("--min-hit", type=float, default=0.0, help="exit 1 if Hit@k is below this")
    ap.add_argument("--compare", type=Path, help="earlier results JSON to diff against")
    ap.add_argument("--label", default="", help="free-text note stored with the run")
    ap.add_argument(
        "--min-score",
        type=float,
        default=None,
        help="override MIN_SCORE for this run (0 disables the Qdrant-score cut-off)",
    )
    args = ap.parse_args()
    if args.min_score is not None:
        cfg.MIN_SCORE = args.min_score

    from rag.retriever import retrieve  # imported late: loads embedding + reranker models

    cases = load_cases(args.golden)
    results: list[tuple[list[str], set[str]]] = []
    misses = []
    for case in cases:
        expected = set(case["expected_urls"])
        urls = [c.url for c in retrieve(case["question"], top_k=args.k)]
        results.append((urls, expected))
        if not hit_at_k(urls, expected, args.k):
            misses.append((case["question"], dedupe_urls(urls)[: args.k]))

    summary = summarize(results, args.k).as_dict()
    run = {
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "label": args.label,
        "k": args.k,
        "embedding_model": cfg.EMBEDDING_MODEL,
        "sparse_enabled": cfg.SPARSE_ENABLED,
        "min_score": cfg.MIN_SCORE,
        **summary,
    }

    table = Table(title=f"Retrieval eval  ({summary['cases']} cases, k={args.k})")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    previous = json.loads(args.compare.read_text(encoding="utf-8")) if args.compare else None
    for key in ("hit_at_k", "recall_at_k", "mrr"):
        cell = f"{summary[key]:.3f}"
        if previous and key in previous:
            cell += f"  ({summary[key] - previous[key]:+.3f})"
        table.add_row(key, cell)
    console.print(table)

    for question, got in misses:
        console.print(f"[red]MISS[/red] {question}")
        for url in got:
            console.print(f"       got {url}")

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{datetime.now(UTC):%Y%m%dT%H%M%S}.json"
    out.write_text(json.dumps(run, indent=2), encoding="utf-8")
    console.print(f"saved {out.relative_to(ROOT)}")

    return 1 if summary["hit_at_k"] < args.min_hit else 0


if __name__ == "__main__":
    sys.exit(main())
