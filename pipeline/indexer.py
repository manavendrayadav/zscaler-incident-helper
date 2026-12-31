"""
Upsert text chunks and their embeddings into Qdrant.
Supports both dense-only and hybrid (dense+sparse) collections.
Chunk IDs are deterministic (MD5 of url|section|idx) — safe to upsert repeatedly.
"""

import json
import time
from typing import Any, Union

import numpy as np
from rich.console import Console

from config import cfg

console = Console(highlight=False, emoji=False)


def _get_client():
    from qdrant_client import QdrantClient

    # timeout=120s: default 5s is too short for large batch upserts (13k+ vectors)
    return QdrantClient(host=cfg.QDRANT_HOST, port=cfg.QDRANT_PORT, timeout=120)


def check_qdrant_reachable() -> None:
    """Pre-flight: verify Qdrant is up before doing any work. Exits cleanly if not."""
    import httpx

    url = f"http://{cfg.QDRANT_HOST}:{cfg.QDRANT_PORT}/healthz"
    try:
        r = httpx.get(url, timeout=5)
        r.raise_for_status()
    except Exception:
        console.print(
            f"[bold red]Cannot reach Qdrant at {cfg.QDRANT_HOST}:{cfg.QDRANT_PORT}.[/bold red]\n"
            "Is the Docker stack running?  Start it with:  [bold]make up[/bold]"
        )
        raise SystemExit(1)

    # Version compatibility warning — compare the live server version with the client
    try:
        from importlib.metadata import version as pkg_version

        base = f"http://{cfg.QDRANT_HOST}:{cfg.QDRANT_PORT}/"
        server_version = httpx.get(base, timeout=5).json()["version"]
        warning = version_skew_warning(pkg_version("qdrant-client"), server_version)
        if warning:
            console.print(f"[bold yellow]{warning}[/bold yellow]")
    except Exception:
        pass  # skip silently if the server or package metadata is unavailable


def version_skew_warning(client_version: str, server_version: str) -> str | None:
    """Return a warning if qdrant-client and server differ by more than one minor version."""
    from packaging.version import Version

    client, server = Version(client_version), Version(server_version)
    if client.major == server.major and abs(client.minor - server.minor) <= 1:
        return None
    return (
        f"WARN: qdrant-client {client} is incompatible with server v{server} "
        "(minor diff > 1).\n"
        f"Fix: match them — set the qdrant image in docker-compose.yml to v{client.major}."
        f"{client.minor}.x, or install qdrant-client {server.major}.{server.minor}.*."
    )


def ensure_collection(client=None) -> None:
    """Create the Qdrant collection if it doesn't exist."""
    from qdrant_client.models import Distance, VectorParams

    client = client or _get_client()
    existing = [c.name for c in client.get_collections().collections]
    if cfg.COLLECTION_NAME not in existing:
        if cfg.SPARSE_ENABLED:
            from qdrant_client.models import SparseIndexParams, SparseVectorParams

            client.create_collection(
                collection_name=cfg.COLLECTION_NAME,
                vectors_config={
                    "dense": VectorParams(size=cfg.EMBEDDING_DIM, distance=Distance.COSINE),
                },
                sparse_vectors_config={
                    "sparse": SparseVectorParams(index=SparseIndexParams()),
                },
            )
            console.print(
                f"[green]OK[/] Created hybrid collection: [bold]{cfg.COLLECTION_NAME}[/] (dense={cfg.EMBEDDING_DIM}d + sparse)"
            )
        else:
            client.create_collection(
                collection_name=cfg.COLLECTION_NAME,
                vectors_config=VectorParams(size=cfg.EMBEDDING_DIM, distance=Distance.COSINE),
            )
            console.print(
                f"[green]OK[/] Created collection: [bold]{cfg.COLLECTION_NAME}[/] (dense={cfg.EMBEDDING_DIM}d)"
            )
    else:
        console.print(f"[dim]Collection '{cfg.COLLECTION_NAME}' already exists.[/dim]")


def delete_chunks_by_ids(chunk_ids: list[str], client=None) -> None:
    """Remove specific points from Qdrant (used during incremental re-index)."""
    from qdrant_client.models import PointIdsList

    if not chunk_ids:
        return
    client = client or _get_client()
    client.delete(
        collection_name=cfg.COLLECTION_NAME,
        points_selector=PointIdsList(points=chunk_ids),
    )


def _upsert_with_retry(
    client,
    collection_name: str,
    points,
    retries: int = 3,
    delay: float = 5.0,
) -> None:
    """Upsert with retry + fresh connection on failure (handles stale connections after long CPU embedding)."""
    for attempt in range(retries):
        try:
            client.upsert(collection_name=collection_name, points=points)
            return
        except Exception as e:
            if attempt < retries - 1:
                console.print(
                    f"  [yellow]Upsert attempt {attempt + 1} failed ({e}), "
                    f"retrying in {delay}s with fresh connection…[/yellow]"
                )
                time.sleep(delay)
                client = _get_client()  # fresh connection avoids stale HTTP state
            else:
                raise


def upsert_chunks(
    chunks: list[dict[str, Any]],
    embeddings: Union[np.ndarray, dict],
    client=None,
    batch_size: int = 32,  # 32 keeps each HTTP call well under timeout; was 64
) -> list[str]:
    """
    Upsert chunks into Qdrant. Accepts dense-only (ndarray) or hybrid (dict) embeddings.
    Returns list of inserted point IDs.
    """
    from qdrant_client.models import PointStruct

    is_hybrid = isinstance(embeddings, dict)
    if is_hybrid:
        dense_vecs = embeddings["dense"]  # (N, DIM)
        sparse_vecs = embeddings["sparse"]  # list of N dicts {token_id: weight}
    else:
        dense_vecs = embeddings
        sparse_vecs = None

    client = client or _get_client()
    point_ids = []

    for i in range(0, len(chunks), batch_size):
        batch_chunks = chunks[i : i + batch_size]
        batch_dense = dense_vecs[i : i + batch_size]
        batch_sparse = sparse_vecs[i : i + batch_size] if sparse_vecs is not None else None

        points = []
        for j, (chunk, vec) in enumerate(zip(batch_chunks, batch_dense)):
            cid = chunk["chunk_id"]
            payload = {"text": chunk["text"], **chunk["metadata"]}

            if is_hybrid and batch_sparse is not None:
                from qdrant_client.models import SparseVector

                sw = batch_sparse[j]  # {token_id_str: weight}
                indices = [int(k) for k in sw]
                values = [float(v) for v in sw.values()]
                points.append(
                    PointStruct(
                        id=cid,
                        vector={
                            "dense": vec.tolist(),
                            "sparse": SparseVector(indices=indices, values=values),
                        },
                        payload=payload,
                    )
                )
            else:
                points.append(PointStruct(id=cid, vector=vec.tolist(), payload=payload))

            point_ids.append(cid)

        _upsert_with_retry(client, cfg.COLLECTION_NAME, points)

    return point_ids


def get_collection_stats(client=None) -> dict:
    """Return basic stats about the collection."""
    client = client or _get_client()
    try:
        info = client.get_collection(cfg.COLLECTION_NAME)
        vectors = (
            getattr(info, "indexed_vectors_count", None) or getattr(info, "vectors_count", 0) or 0
        )
        return {
            "vectors_count": vectors,
            "points_count": info.points_count or 0,
            "status": str(info.status),
        }
    except Exception:
        return {"vectors_count": 0, "points_count": 0, "status": "not_found"}


def update_manifest_chunk_ids(manifest: dict, url_chunk_map: dict[str, list[str]]) -> None:
    """Write chunk_ids back into the crawl manifest after indexing."""
    for url, chunk_ids in url_chunk_map.items():
        if url in manifest:
            manifest[url]["chunk_ids"] = chunk_ids

    if cfg.MANIFEST_FILE.exists():
        with open(cfg.MANIFEST_FILE, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
