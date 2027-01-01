# Changelog

All notable changes to this project will be documented in this file.

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html)

---

## [Unreleased]

## [1.1.0] — 2027-01-01

Not yet tested live: the full `make up` stack, the crawler, the chat UI, Ollama and hosted providers other than Groq.

### Added
- **Retrieval eval harness** — `make eval` scores Hit@k / Recall@k / MRR against `eval/golden.jsonl`, saves each run to `eval/results/` and diffs against an earlier one (`--compare`). Add real incident questions to the golden set.
- **Configurable reranker** — `RERANKER_MODEL` (default unchanged); the Docker build bakes the chosen model into the image. Candidate: `tomaarsen/Qwen3-Reranker-0.6B-seq-cls`.
- **Contextual retrieval (opt-in)** — `make ingest-contextual` has an LLM write one line of context per chunk before embedding. Cached and resumable.
- **Auto product routing (opt-in)** — `AUTO_PRODUCT_ROUTING=true` scopes retrieval to ZIA/ZPA/ZDX when the question clearly names one product; an explicit `product_filter` wins, and a thin result falls back to an unfiltered search.
- `scripts/list_models.py` — lists the model IDs each provider's API currently serves for your keys.
- Anthropic Claude 5 model IDs.

### Changed
- Qdrant server image `v1.14.1` → `v1.18.3` to match `qdrant-client` 1.18. The client/server version check now reads the live server version instead of a hard-coded one.
- Embedding cache records what it was built with (model, contextual on/off) and is no longer reused across different setups.

### Fixed
- Retired hosted models replaced. The default is now `openai/gpt-oss-120b` (Groq shut down `llama-3.3-70b-versatile` for free and developer accounts); the OpenAI, OpenRouter and Anthropic lists were updated too. **If your `.env` sets `DEFAULT_MODEL`, update it.**
- OpenRouter model IDs (any name containing `/`) could not be selected.
- Claude requests failed: `temperature` is no longer sent, and thinking blocks are skipped when reading the reply.
- The Ollama vision model `qwen2-vl:7b` does not exist in the Ollama registry; `make ollama-vision` now pulls `qwen2.5vl:7b`.
- `make typecheck` passes again.
- `ingest.py --reset` recreated a dense-only collection, which rejects hybrid (dense + sparse) upserts; it now builds the correct schema.
- Chunks under a heading repeated on one page shared an ID and silently overwrote each other (52 of 13,802 chunks on the current corpus). Repeats now get their own ID; other IDs are unchanged. Run `make ingest` again to recover them in an existing index.

### Security
- New `LOGS_LOCAL_ONLY` setting (off by default) refuses pasted logs on hosted models.
- Requests with attached images are refused (400) unless the selected model is local (Ollama). Previously a screenshot was forwarded to whichever hosted provider was selected.

### Fixed (Docker)
- The `rag-api` container now reaches Ollama with the sample `.env` (override with `OLLAMA_DOCKER_URL`).
- `make reset-db` removes only the Qdrant volume instead of every Docker volume.

### Documentation
- Corrected docs to match the code: removed the `[product:…]` and `[log analysis]` prefixes (never implemented), fixed default API key and model prefix, noted that attached images are sent to whichever provider is selected, and warned that `make reset-db` deletes all Docker volumes.

## [1.0.0] — 2026-05-30

### Added
- **RAG pipeline** — full Retrieval-Augmented Generation stack over Zscaler's public documentation
  - Crawl4AI-powered sitemap crawler (1,825 pages across ZIA, ZPA, ZDX, Deception)
  - bge-m3 hybrid dense+sparse embeddings (1024-dim, MTEB 64.3) stored in Qdrant
  - Cross-encoder re-ranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`) with configurable `MIN_SCORE` threshold
  - Deterministic chunk IDs (MD5) for safe re-ingest without duplicates
- **LLM providers** — OpenAI-compatible factory supporting Groq, OpenRouter, and Ollama (local/private)
- **Log analysis mode** — auto-detects pasted log content; Drain3 template mining extracts structured signals for retrieval
- **Vision/screenshot mode** — Ollama vision models (llava, moondream, qwen2-vl:7b) read error screenshots locally
- **OpenWebUI integration** — full chat interface via OpenAI-compatible `/v1/chat/completions` endpoint
- **`make doctor`** — Rich terminal health checker for all services, API keys, knowledge base, and Qdrant stats
- **`make validate-config`** — pre-flight validator for API keys, Qdrant connectivity, and embedding dimension
- **6 SOP documents** — initial-setup, daily-operations, knowledge-base, incident-investigation, llm-providers, troubleshooting
- **Incremental crawl** — `make update` crawls only pages changed since last run (via sitemap `lastmod`)
- **Embedding cache** — `scripts/ingest.py` saves embeddings to disk so a failed upsert never requires re-embedding
- **Docker-first design** — `docker compose up` starts the full stack; bge-m3 baked into image at build time

### Security
- Fixed auth bypass: empty `Authorization` header now correctly returns 401 (was silently passing)
- Removed DeepSeek provider — API routes to China, unacceptable for corporate incident logs
- CORS restricted via `ALLOWED_ORIGINS` env var (replaces hardcoded `allow_origins=["*"]`)
- Bearer token authentication on all `/v1/*` endpoints

### Fixed
- PyTorch fork-safety crash: removed `--workers 1` from uvicorn (forked subprocess corrupted bge-m3 thread pool)
- Qdrant upsert `ReadTimeout`: increased client timeout to 120s, reduced batch size to 32
- OpenWebUI connection: fixed `OPENAI_API_BASE_URLS` env var (plural form required by current OpenWebUI versions)
- Crawl memory leak: replaced per-page `asyncio.run()` loop with single event loop + browser restart every 100 pages

---

## Version History

| Version | Date | Notes |
|---------|------|-------|
| 1.1.0 | 2027-01-01 | Current hosted models, provider and model ID fixes, retrieval eval harness |
| 1.0.0 | 2026-05-30 | Initial public release |
