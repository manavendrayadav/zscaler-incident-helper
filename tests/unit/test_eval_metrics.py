from rag.eval_metrics import (
    dedupe_urls,
    hit_at_k,
    recall_at_k,
    reciprocal_rank,
    summarize,
)

A, B, C = "https://x/a", "https://x/b", "https://x/c"


def test_dedupe_keeps_first_occurrence_order():
    assert dedupe_urls([A, B, A, C, B]) == [A, B, C]


def test_hit_at_k_respects_cutoff():
    assert hit_at_k([A, B, C], {C}, k=3) == 1.0
    assert hit_at_k([A, B, C], {C}, k=2) == 0.0


def test_hit_at_k_counts_deduped_rank_not_chunk_rank():
    # three chunks of A then B: B is URL-rank 2, so it is inside k=2
    assert hit_at_k([A, A, A, B], {B}, k=2) == 1.0


def test_recall_at_k_partial():
    assert recall_at_k([A, B], {A, C}, k=5) == 0.5
    assert recall_at_k([A], set(), k=5) == 0.0


def test_reciprocal_rank():
    assert reciprocal_rank([A, B, C], {B}) == 0.5
    assert reciprocal_rank([A, B], {C}) == 0.0


def test_summarize_averages_and_handles_empty():
    s = summarize([([A], {A}), ([B], {C})], k=5)
    assert s.cases == 2 and s.hit_at_k == 0.5 and s.mrr == 0.5
    assert summarize([], k=5).cases == 0
