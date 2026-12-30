"""Unit tests for rag.query_router and the auto-routing path in rag.retriever.retrieve."""

import pytest

import rag.retriever as retriever
from rag.query_router import detect_product
from rag.retriever import SourceChunk


@pytest.mark.parametrize(
    "query, expected",
    [
        ("ZPA App Connector is not connecting", "zpa"),
        ("users cannot reach the application segment", "zpa"),
        ("SSL inspection breaks pinned apps", "zia"),
        ("how do I use a PAC file", "zia"),
        ("ZDX score dropped for a user", "zdx"),
        ("web probe is failing", "zdx"),
    ],
)
def test_single_product_is_detected(query, expected):
    assert detect_product(query) == expected


@pytest.mark.parametrize(
    "query",
    [
        "tunnel is down",  # no product named
        "ZPA app connector and ZIA pac file both fail",  # two products -> ambiguous
        "the plan is great",  # 'zia'/'nss' must match whole words only
        "",
    ],
)
def test_ambiguous_or_generic_returns_none(query):
    assert detect_product(query) is None


def chunk(url: str) -> SourceChunk:
    return SourceChunk("id", "text", url, "t", "zpa", "s", 0.9)


@pytest.fixture
def stubbed(monkeypatch):
    calls = []

    def fake_fetch(client, emb, limit, product):
        calls.append(product)
        return fetch_results[product]

    fetch_results: dict = {}
    monkeypatch.setattr(retriever, "embed_query", lambda q: [0.0])
    monkeypatch.setattr(retriever, "_get_qdrant_client", lambda: object())
    monkeypatch.setattr(retriever, "_fetch_candidates", fake_fetch)
    return calls, fetch_results


def test_routing_off_by_default_searches_unfiltered(stubbed, monkeypatch):
    calls, results = stubbed
    monkeypatch.setattr(retriever.cfg, "AUTO_PRODUCT_ROUTING", False)
    results[None] = [chunk("a"), chunk("b")]
    retriever.retrieve("ZPA app connector down", top_k=5)
    assert calls == [None]


def test_routing_on_scopes_to_detected_product(stubbed, monkeypatch):
    calls, results = stubbed
    monkeypatch.setattr(retriever.cfg, "AUTO_PRODUCT_ROUTING", True)
    results["zpa"] = [chunk("a"), chunk("b")]
    retriever.retrieve("ZPA app connector down", top_k=5)
    assert calls == ["zpa"]


def test_routing_falls_back_when_scoped_search_finds_too_little(stubbed, monkeypatch):
    calls, results = stubbed
    monkeypatch.setattr(retriever.cfg, "AUTO_PRODUCT_ROUTING", True)
    results["zpa"] = [chunk("a")]
    results[None] = [chunk("a"), chunk("b"), chunk("c")]
    out = retriever.retrieve("ZPA app connector down", top_k=5)
    assert calls == ["zpa", None] and len(out) == 3


def test_explicit_filter_beats_auto_routing_and_never_falls_back(stubbed, monkeypatch):
    calls, results = stubbed
    monkeypatch.setattr(retriever.cfg, "AUTO_PRODUCT_ROUTING", True)
    results["zdx"] = [chunk("a")]
    retriever.retrieve("ZPA app connector down", top_k=5, product_filter="zdx")
    assert calls == ["zdx"]
