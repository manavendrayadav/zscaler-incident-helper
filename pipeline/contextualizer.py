"""
Contextual retrieval (opt-in): give every chunk a one-line "where am I" context before
embedding it, so a chunk like "Restart the service" is embedded together with which
product and procedure it belongs to. Anthropic reports large drops in failed retrievals
from this technique; measure it here with `make eval` before and after.

The context is stored in chunk["metadata"]["context"] and only used to build the text that
is embedded (see pipeline.embedder.embedding_text). The chunk text shown to the LLM at answer
time is unchanged.

Costs one LLM call per chunk, so it only runs on `python scripts/ingest.py --contextual`.
Results are cached per chunk (data/context_cache.jsonl), so an interrupted run resumes and a
re-run only pays for chunks whose text changed.
"""

import hashlib
import json
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from config import cfg
from pipeline.chunker import _parse_frontmatter

MAX_DOC_CHARS = 24_000  # long pages are truncated in the prompt to bound cost

PROMPT = """<document title="{title}" product="{product}">
{document}
</document>

Here is a chunk from that document:
<chunk>
{chunk}
</chunk>

Write one or two short sentences that situate this chunk within the overall document \
(the Zscaler product, the feature or procedure, and what the chunk covers) so a search for \
it is more likely to find it. Answer with only that context."""


def cache_key(chunk: dict[str, Any]) -> str:
    """Stable key: same chunk id and same text -> same key; edited text invalidates it."""
    digest = hashlib.sha1(chunk["text"].encode("utf-8")).hexdigest()[:12]
    return f"{chunk['chunk_id']}:{digest}"


def build_prompt(document: str, chunk: dict[str, Any]) -> str:
    meta = chunk["metadata"]
    return PROMPT.format(
        title=meta.get("title", ""),
        product=meta.get("product", ""),
        document=document[:MAX_DOC_CHARS],
        chunk=chunk["text"],
    )


def make_llm_complete(provider_name: str | None = None, model: str | None = None):
    """Return complete(prompt) -> str using the configured LLM provider."""
    from llm.base import Message
    from llm.factory import get_provider

    provider = get_provider(provider_name or cfg.CONTEXT_PROVIDER or cfg.DEFAULT_PROVIDER)
    model_name = model or cfg.CONTEXT_MODEL or cfg.DEFAULT_MODEL

    def complete(prompt: str) -> str:
        resp = provider.complete(
            [Message(role="user", content=prompt)],
            model=model_name,
            temperature=0.0,
            # A cap, not a target: reasoning models spend part of it before the answer.
            max_tokens=1024,
        )
        return resp.content.strip()

    return complete


def _load_cache(path: Path) -> dict[str, str]:
    cache: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                cache[row["key"]] = row["context"]
    return cache


def _document_text(source_file: str) -> str:
    path = cfg.RAW_DIR / source_file
    if not path.exists():
        return ""
    _, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
    return body


def _call_with_retry(complete: Callable[[str], str], prompt: str, attempts: int = 3) -> str | None:
    for attempt in range(attempts):
        try:
            return complete(prompt)
        except Exception:
            if attempt < attempts - 1:
                time.sleep(2**attempt)  # 1s, 2s: rides out short rate-limit windows
    return None


def contextualize_chunks(
    chunks: list[dict[str, Any]],
    complete: Callable[[str], str],
    cache_path: Path,
    workers: int | None = None,
) -> dict[str, int]:
    """
    Fill chunk["metadata"]["context"] for every chunk. Returns counts:
    {"total", "cached", "generated", "failed"}. A failed chunk simply has no context.
    """
    cache = _load_cache(cache_path)
    lock = threading.Lock()
    stats = {"total": len(chunks), "cached": 0, "generated": 0, "failed": 0}

    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for chunk in chunks:
        by_file[chunk["metadata"].get("source_file", "")].append(chunk)

    cache_path.parent.mkdir(parents=True, exist_ok=True)

    def work(source_file: str, file_chunks: list[dict[str, Any]]) -> None:
        document = _document_text(source_file)
        for chunk in file_chunks:
            key = cache_key(chunk)
            if key in cache:
                chunk["metadata"]["context"] = cache[key]
                with lock:
                    stats["cached"] += 1
                continue
            context = _call_with_retry(complete, build_prompt(document, chunk))
            if not context:
                with lock:
                    stats["failed"] += 1
                continue
            chunk["metadata"]["context"] = context
            with lock:
                cache[key] = context
                stats["generated"] += 1
                with cache_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"key": key, "context": context}) + "\n")

    with ThreadPoolExecutor(max_workers=workers or cfg.CONTEXT_WORKERS) as pool:
        futures = [pool.submit(work, sf, fc) for sf, fc in by_file.items()]
        for fut in futures:
            fut.result()

    return stats
