"""
Semantic retrieval from Qdrant with cross-encoder re-ranking.

Pipeline:
  1. Embed query (dense vector, or dense+sparse for bge-m3 hybrid)
  2. Fetch top-N candidates from Qdrant (4× top_k, max 20)
     - Hybrid: prefetch dense + sparse, merge with RRF fusion
     - Dense-only: standard cosine search
  3. Re-rank with cross-encoder (ms-marco-MiniLM-L-6-v2)
  4. Filter out chunks below cfg.MIN_SCORE
  5. Return top_k results
"""

from dataclasses import dataclass

from config import cfg
from pipeline.embedder import embed_query
from rag.query_router import detect_product


@dataclass
class SourceChunk:
    chunk_id: str
    text: str
    url: str
    title: str
    product: str
    section: str
    score: float  # cosine similarity, 0–1


_reranker = None
_qdrant_client = None


def _get_qdrant_client():
    """Return a module-level cached QdrantClient (avoids new connection pool per query)."""
    global _qdrant_client
    if _qdrant_client is None:
        from qdrant_client import QdrantClient

        _qdrant_client = QdrantClient(host=cfg.QDRANT_HOST, port=cfg.QDRANT_PORT, timeout=30)
    return _qdrant_client


def _get_reranker():
    global _reranker
    if _reranker is None:
        from sentence_transformers import CrossEncoder

        _reranker = CrossEncoder(cfg.RERANKER_MODEL)
    return _reranker


def _hits_to_chunks(hits) -> list[SourceChunk]:
    chunks = []
    for hit in hits:
        payload = hit.payload or {}
        chunks.append(
            SourceChunk(
                chunk_id=str(hit.id),
                text=payload.get("text", ""),
                url=payload.get("url", ""),
                title=payload.get("title", ""),
                product=payload.get("product", ""),
                section=payload.get("section", ""),
                score=round(hit.score, 4),
            )
        )
    return chunks


def _search_dense(
    client, query_vector: list[float], limit: int, search_filter
) -> list[SourceChunk]:
    response = client.query_points(
        collection_name=cfg.COLLECTION_NAME,
        query=query_vector,
        limit=limit,
        query_filter=search_filter,
        with_payload=True,
    )
    return _hits_to_chunks(response.points)


def _search_hybrid(client, query: dict, limit: int, search_filter) -> list[SourceChunk]:
    """Dense + sparse with RRF fusion via Qdrant's native hybrid search."""
    from qdrant_client.models import Fusion, FusionQuery, Prefetch, SparseVector

    dense_vec = query["dense"]
    sparse_w = query["sparse"]
    indices = [int(k) for k in sparse_w]
    values = [float(v) for v in sparse_w.values()]

    response = client.query_points(
        collection_name=cfg.COLLECTION_NAME,
        prefetch=[
            Prefetch(query=dense_vec, using="dense", limit=limit),
            Prefetch(
                query=SparseVector(indices=indices, values=values), using="sparse", limit=limit
            ),
        ],
        query=FusionQuery(fusion=Fusion.RRF),
        limit=limit,
        query_filter=search_filter,
        with_payload=True,
    )
    return _hits_to_chunks(response.points)


def _fetch_candidates(
    client, query_embedding, limit: int, product: str | None
) -> list[SourceChunk]:
    """Search Qdrant (hybrid or dense), optionally restricted to one product."""
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    search_filter = None
    if product:
        search_filter = Filter(
            must=[FieldCondition(key="product", match=MatchValue(value=product))]
        )
    if isinstance(query_embedding, dict):
        return _search_hybrid(client, query_embedding, limit, search_filter)
    return _search_dense(client, query_embedding, limit, search_filter)


def retrieve(
    query: str,
    top_k: int | None = None,
    product_filter: str | None = None,
) -> list[SourceChunk]:
    """
    Embed the query, fetch candidates from Qdrant, re-rank, and return top_k.

    Args:
        query: The user's incident description or question.
        top_k: Number of chunks to return (defaults to cfg.TOP_K).
        product_filter: Optional Zscaler product slug to restrict results
                        (e.g. "zia", "zpa", "zdx").
    """
    top_k = top_k or cfg.TOP_K
    query_embedding = embed_query(query)
    client = _get_qdrant_client()
    candidate_limit = min(top_k * 4, 20)

    # Optional auto-routing: scope to the product the question is clearly about. Only applies
    # when the caller gave no explicit filter, and falls back to an unfiltered search if the
    # scoped one finds too little (wrong guess must never hide the right page).
    auto_routed = False
    if not product_filter and cfg.AUTO_PRODUCT_ROUTING:
        product_filter = detect_product(query)
        auto_routed = product_filter is not None

    candidates = _fetch_candidates(client, query_embedding, candidate_limit, product_filter)
    if auto_routed and len(candidates) < 2:
        candidates = _fetch_candidates(client, query_embedding, candidate_limit, None)

    if not candidates:
        return []

    # Re-rank with cross-encoder if we have more candidates than needed
    if len(candidates) > top_k:
        reranker = _get_reranker()
        ce_scores = reranker.predict([(query, c.text) for c in candidates])
        ranked = sorted(zip(ce_scores, candidates), key=lambda x: -x[0])
        candidates = [c for _, c in ranked]

    # Apply minimum relevance threshold (on original Qdrant cosine scores)
    candidates = [c for c in candidates if c.score >= cfg.MIN_SCORE]

    return candidates[:top_k]
