"""Unit tests for pipeline.contextualizer and embedder.embedding_text (no network, no models)."""

import json

import pytest

import pipeline.contextualizer as ctx
from pipeline.embedder import embedding_text


def make_chunk(cid: str, text: str, source_file: str = "page.md") -> dict:
    return {
        "chunk_id": cid,
        "text": text,
        "metadata": {"title": "T", "product": "zpa", "source_file": source_file},
    }


@pytest.fixture(autouse=True)
def raw_dir(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "page.md").write_text("---\nurl: https://x\n---\nFull page body", encoding="utf-8")
    monkeypatch.setattr(ctx.cfg, "RAW_DIR", raw)
    monkeypatch.setattr(ctx.time, "sleep", lambda _s: None)  # no real backoff in tests
    return raw


def test_embedding_text_prefixes_context_only_when_present():
    plain = make_chunk("1", "body")
    assert embedding_text(plain) == "body"
    plain["metadata"]["context"] = "ZPA connector page"
    assert embedding_text(plain) == "ZPA connector page\n\nbody"


def test_prompt_contains_document_and_chunk():
    prompt = ctx.build_prompt("DOC", make_chunk("1", "the chunk"))
    assert "DOC" in prompt and "the chunk" in prompt and 'product="zpa"' in prompt


def test_generates_context_and_writes_cache(tmp_path):
    chunks = [make_chunk("1", "a"), make_chunk("2", "b")]
    cache = tmp_path / "cache.jsonl"
    stats = ctx.contextualize_chunks(chunks, lambda p: "CTX", cache, workers=2)
    assert stats == {"total": 2, "cached": 0, "generated": 2, "failed": 0}
    assert all(c["metadata"]["context"] == "CTX" for c in chunks)
    assert len(cache.read_text(encoding="utf-8").splitlines()) == 2


def test_second_run_uses_cache_and_makes_no_calls(tmp_path):
    cache = tmp_path / "cache.jsonl"
    ctx.contextualize_chunks([make_chunk("1", "a")], lambda p: "CTX", cache)
    calls = []

    def fail_if_called(prompt):
        calls.append(prompt)
        return "NEW"

    chunks = [make_chunk("1", "a")]
    stats = ctx.contextualize_chunks(chunks, fail_if_called, cache)
    assert calls == [] and stats["cached"] == 1
    assert chunks[0]["metadata"]["context"] == "CTX"


def test_edited_chunk_text_invalidates_cache(tmp_path):
    cache = tmp_path / "cache.jsonl"
    ctx.contextualize_chunks([make_chunk("1", "old text")], lambda p: "OLD", cache)
    chunks = [make_chunk("1", "new text")]
    stats = ctx.contextualize_chunks(chunks, lambda p: "NEW", cache)
    assert stats["generated"] == 1 and chunks[0]["metadata"]["context"] == "NEW"


def test_failures_are_counted_and_do_not_abort(tmp_path):
    def flaky(prompt):
        if "bad" in prompt:
            raise RuntimeError("rate limited")
        return "OK"

    chunks = [make_chunk("1", "good"), make_chunk("2", "bad chunk")]
    stats = ctx.contextualize_chunks(chunks, flaky, tmp_path / "c.jsonl", workers=1)
    assert stats["generated"] == 1 and stats["failed"] == 1
    assert "context" not in chunks[1]["metadata"]


def test_cache_rows_are_valid_json(tmp_path):
    cache = tmp_path / "c.jsonl"
    ctx.contextualize_chunks([make_chunk("9", "x")], lambda p: "CTX", cache)
    row = json.loads(cache.read_text(encoding="utf-8").splitlines()[0])
    assert row["context"] == "CTX" and row["key"].startswith("9:")
