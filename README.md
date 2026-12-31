# Zscaler RAG Incident Helper

[![CI](https://github.com/manavendrayadav/zscaler-incident-helper/actions/workflows/ci.yml/badge.svg)](https://github.com/manavendrayadav/zscaler-incident-helper/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Docker](https://img.shields.io/badge/docker-compose-2496ED?logo=docker&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.139%2B-009688?logo=fastapi&logoColor=white)
![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-D7FF64?logo=ruff&logoColor=black)

A **self-hosted, portable RAG system** for Zscaler incident resolution. Describe an incident in plain English — get back structured Root Cause Analysis, Step-by-Step Resolution, Verification Steps, and source links, all grounded in real Zscaler documentation.

Built for security engineering teams who are tired of manually searching `help.zscaler.com` during incidents.

---

## Architecture

```mermaid
flowchart TD
    U([Engineer]) --> UI["OpenWebUI :3000"]
    UI -->|OpenAI-compatible API| API["RAG API :8000 (FastAPI)"]
    API -->|hybrid search + rerank| Q[("Qdrant :6333")]
    API -->|prompt + retrieved docs| H["Hosted LLMs: Groq, OpenAI, Anthropic, OpenRouter"]
    API -->|text and screenshots| O["Ollama (local)"]
    S["Zscaler sitemap"] --> C["Crawl4AI :11235"]
    C -->|markdown| I["Ingest: chunk + embed (bge-m3)"]
    I -->|upsert| Q
```

---

## Engineering highlights

- **Hybrid retrieval**: dense + sparse `bge-m3` vectors fused with Reciprocal Rank Fusion in Qdrant, then cross-encoder re-ranking
- **Measurable quality**: an eval harness reports Hit@k, Recall@k and MRR against a golden set (`make eval`)
- **Opt-in retrieval upgrades**: contextual retrieval, automatic product routing, swappable reranker
- **Idempotent ingestion**: deterministic chunk IDs, incremental crawling, resumable embedding cache
- **CI**: ruff lint and format checks, unit tests, version-drift audit, CodeQL, Dependabot

---

## Screenshots

**API reference** (`http://localhost:8000/docs`)

<img src="docs/images/api-reference.png" width="700" alt="Swagger UI listing the health, stats, status, models and chat completions endpoints">

**Privacy guard:** a screenshot sent to a hosted model is refused before any LLM call

<img src="docs/images/screenshot-refused.png" width="700" alt="HTTP 400 response saying images are only accepted by local models">

_Captured from the running API with the embedding model, database and LLM stubbed._

---

## Features

- **OpenAI-compatible API** — drop-in for any OpenAI SDK client or UI
- **5 LLM providers** — Groq, OpenAI, Anthropic, OpenRouter, Ollama (swap at query time)
- **Local embeddings** — `BAAI/bge-m3` by default, with dense and sparse retrieval when enabled; no embedding API calls
- **Incremental crawling** — manifest-based; only re-crawls new/changed pages
- **Per-product filtering** — scope retrieval to ZIA, ZPA, ZDX or Deception
- **Log and screenshot analysis** — paste a log, or attach a screenshot to a local vision model
- **System health checker** — `make doctor` shows everything at a glance
- **Docker Compose stack**: `make up` starts every service; `make crawl` and `make ingest` build the knowledge base

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/manavendrayadav/zscaler-incident-helper
cd zscaler-incident-helper

# 2. Configure — add at minimum GROQ_API_KEY (free at console.groq.com)
cp .env.example .env

# 3. Install host Python deps (needed for make crawl / make ingest / make doctor)
make setup

# 4. Start all Docker services
make up

# 5. Crawl Zscaler docs (saves markdown only — no embedding, safe on CPU)
make crawl

# 6. Embed + index into Qdrant (run after crawl finishes)
make ingest

# 7. Open the chat UI
open http://localhost:3000   # or visit manually
```

Sign up on first visit (first user becomes admin) → Settings → Connections → verify `http://rag-api:8000/v1` is listed → select a `zih/` model → start chatting.

> **Privacy:** attached screenshots are accepted only by local `zih/ollama-*` models. Pasted text, including logs, goes to whichever model you select, so choose a local one for anything internal, or set `LOGS_LOCAL_ONLY=true` to refuse detected logs on hosted models.

**Check everything is healthy:**
```bash
make doctor
```

---

## Configuration (`.env`)

Copy `.env.example` to `.env` and fill in your values.

**Before sharing access:** replace the example `API_KEY` and `WEBUI_SECRET_KEY` values with unique, strong secrets in `.env`; do not commit that file. The example token in commands below must match your configured `API_KEY`. Keep services restricted to trusted networks.

| Variable | Default | Description |
|---|---|---|
| `GROQ_API_KEY` | _(optional)_ | Get free at [console.groq.com](https://console.groq.com) |
| `OPENAI_API_KEY` | _(optional)_ | [platform.openai.com](https://platform.openai.com) |
| `ANTHROPIC_API_KEY` | _(optional)_ | [console.anthropic.com](https://console.anthropic.com) |
| `OPENROUTER_API_KEY` | _(optional)_ | [openrouter.ai](https://openrouter.ai) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama endpoint for host scripts. The Docker API uses `OLLAMA_DOCKER_URL` (default `http://ollama:11434`) |
| `DEFAULT_PROVIDER` | `groq` | LLM provider used when none specified |
| `DEFAULT_MODEL` | `llama-3.3-70b-versatile` | Model used when none specified |
| `QDRANT_HOST` | `localhost` | Qdrant hostname (docker-compose sets `qdrant` for the API) |
| `QDRANT_PORT` | `6333` | Qdrant port |
| `COLLECTION_NAME` | `zscaler_docs` | Qdrant collection name |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | Embedding model (hybrid dense+sparse) |
| `CHUNK_SIZE` | `1500` | Max characters per chunk |
| `TOP_K` | `5` | Chunks retrieved per query |
| `API_KEY` | `zih-api` | Bearer token for the RAG API |
| `CRAWL4AI_BASE_URL` | `http://localhost:11235` | Crawl4AI service URL |
| `MIN_SCORE` | `0.3` | Drops chunks whose Qdrant search score is below this |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Cross-encoder; rebuild `rag-api` after changing |
| `AUTO_PRODUCT_ROUTING` | `false` | Scope retrieval when a question names one product |
| `CONTEXT_PROVIDER` / `CONTEXT_MODEL` | _(default LLM)_ | Model used by `make ingest-contextual` |

See [`.env.example`](.env.example) for the full list.

---

## Available Models

| Provider | Models | Notes |
|---|---|---|
| **Groq** | `llama-3.3-70b-versatile`, `llama-3.1-8b-instant`, `mixtral-8x7b`, `gemma2-9b` | Free tier, fast |
| **OpenAI** | `gpt-4o`, `gpt-4o-mini`, `gpt-4-turbo`, `gpt-3.5-turbo` | Pay-per-use |
| **Anthropic** | `claude-fable-5-2`, `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5` (older 4.x IDs still listed) | Pay-per-use |
| **OpenRouter** | `anthropic/claude-sonnet-4-5`, `openai/gpt-4o-mini`, `meta-llama/llama-3.3-70b-instruct`, `google/gemini-flash-1.5`, `mistralai/mistral-nemo` | Pay-per-use aggregator |
| **Ollama** | `llama3.2`, `llama3.1`, `mistral`, `phi3`, `gemma2`, `qwen2.5`; vision: `llama3.2-vision`, `llava`, `moondream`, `qwen2-vl:7b` | **Fully local/private** |

Hosted model IDs change over time; `python scripts/list_models.py` shows what your keys can use.

Model selector format in OpenWebUI: `zih/{provider}-{model-slug}`

---

## API Reference

Base URL: `http://localhost:8000`

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | No | Qdrant connectivity + chunk count |
| `GET` | `/stats` | No | Collection vector counts |
| `GET` | `/v1/status` | No | Full system status (services, KB, config) |
| `GET` | `/v1/models` | Bearer | List all available RAG models |
| `POST` | `/v1/chat/completions` | Bearer | RAG query — OpenAI-compatible |

**Example query:**
```bash
curl -s -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer zih-api" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "zih/groq-llama-3-3-70b-versatile",
    "messages": [{"role": "user", "content": "ZPA App Connector is not connecting"}]
  }'
```

**Optional RAG parameters** (extra fields on the request body):
- `top_k` (int, default 5) — number of chunks to retrieve
- `product_filter` (string) — `"zia"`, `"zpa"`, `"zdx"` or `"deception"` to scope results

---

## make doctor

Run `make doctor` (or `python scripts/doctor.py`) to get a full system health report:

```
╭─────────────────────────────────────────╮
│  Zscaler RAG  —  System Doctor          │
│  2026-05-28 10:00 UTC                   │
╰─────────────────────────────────────────╯

Services
 Service      Container         HTTP                    Status
 qdrant       zih-qdrant    http://localhost:6333   OK
 crawl4ai     zih-crawl4ai  http://localhost:11235  OK
 rag-api      zih-api   http://localhost:8000   OK
 open-webui   open-webui        http://localhost:3000   OK

API Keys
 Provider    Key     Tested
 groq        SET     valid
 openai      SET     --
 anthropic   MISSING --
 openrouter  SET     --
 ollama      http://localhost:11434   3 model(s) pulled

Knowledge Base
 Pages crawled : 28     ZIA: 10  ZPA: 17  ZDX: 1
 Pages indexed : 28
 Pages stale   : 0
 Raw .md files : 28

Qdrant
 Collection : zscaler_docs   Status: green
 Chunks     : 178   ZIA: 52  ZPA: 118  ZDX: 8

╭────────────────────────────────────────────────╮
│  OK WITH WARNINGS  9 passed  1 warning  0 fail │
╰────────────────────────────────────────────────╯
```

Exit codes: `0` = all OK, `1` = warnings only, `2` = failures.

---

## Scaling to More Pages

`make crawl` fetches every page in the Zscaler sitemap that is new or changed since the last run. To limit it to one product, run `python scripts/crawl_all.py --product zpa --no-ingest`.

```bash
# Incremental: only crawl new/changed pages from the live sitemap
make update
make ingest

# Rebuild the search index from the pages already crawled
python scripts/ingest.py --reset
```

## Measuring retrieval quality

```bash
python scripts/eval_retrieval.py --label baseline
# change one setting, then compare
python scripts/eval_retrieval.py --label rerank --compare eval/results/<baseline-file>.json
```

The golden set in [`eval/golden.jsonl`](eval/golden.jsonl) is a small seed set; add real incident questions before trusting the numbers.

---

## Makefile Targets

| Target | Description |
|---|---|
| `make setup` | Install host Python deps + Playwright browser |
| `make uninstall` | Remove Python deps and Playwright browser (reverses `make setup`) |
| `make clean` | Wipe Docker volumes, crawled data, and caches (**destructive**) |
| `make up` | Start full Docker stack |
| `make up-infra` | Start only Qdrant + Crawl4AI |
| `make crawl` | Crawl Zscaler docs — markdown only, **no embedding** (CPU safe) |
| `make ingest` | Embed + index all crawled pages into Qdrant (run after `make crawl`) |
| `make crawl-all` | Full pipeline: crawl then ingest sequentially (CPU safe) |
| `make crawl-gpu` | Crawl + inline ingest every 100 pages (**GPU machines only**) |
| `make update` | Incremental crawl of new/changed pages only (no embedding) |
| `make doctor` | System health check |
| `make down` | Stop all services |
| `make reset-db` | Wipe the Qdrant index only; chat history and Ollama models are kept |
| `make ingest-contextual` | Re-index with LLM-written context per chunk (one LLM call per chunk) |
| `make eval` | Score retrieval against the golden set |
| `make validate-config` | Pre-flight check of keys, Qdrant and embedding size |
| `make logs` | Tail rag-api container logs |
| `make shell` | Shell into rag-api container |

---

## Team Installation

Each team member needs:
- Docker Desktop (any OS)
- A Groq API key (free)
- `make` — **built-in on Linux/macOS; Windows needs one extra step:**

  | Windows option | How |
  |----------------|-----|
  | Chocolatey | `choco install make` |
  | Git Bash | Use Git Bash terminal instead of PowerShell — `make` is included |
  | WSL2 | Run commands inside WSL2 shell — `make` is built in |

  > Can't install `make`? Use `python scripts/doctor.py` instead of `make doctor`, `docker compose up -d` instead of `make up`, etc. Full equivalents in [docs/OPERATIONS.md](docs/OPERATIONS.md).

```bash
git clone https://github.com/manavendrayadav/zscaler-incident-helper
cd zscaler-incident-helper
cp .env.example .env        # add GROQ_API_KEY
make setup                  # install host Python deps + Playwright browser
make up
make crawl                  # crawl docs (markdown only, safe on CPU)
make ingest                 # embed + index into Qdrant
make doctor                 # verify everything is green
```

Then visit `http://localhost:3000`.

---

## System requirements

| | Minimum | Recommended |
|--|---------|-------------|
| **RAM** | 8 GB | 16 GB |
| **CPU** | 4 cores | 8+ cores |
| **Disk** | 15 GB | 25 GB |
| **OS** | Any (Docker required) | Linux/macOS |
| **Initial setup time** | ~4h (CPU embedding) | ~30 min (GPU) |

See [docs/OPERATIONS.md §9](docs/OPERATIONS.md#9-hardware-requirements) for details and GPU setup.

---

## What success looks like

_Illustrative and shortened; real answers depend on the indexed pages and the model._

**Query:** "ZPA App Connector shows AUTH_FAILED after certificate renewal"

```markdown
## Root Cause Analysis
AUTH_FAILED after certificate renewal typically indicates the App Connector
is still presenting the old certificate. The ZPA broker rejects the stale cert.

## Step-by-Step Resolution
1. Delete the old connector in the Zscaler Admin Portal
   (Administration → App Connectors → [connector name] → Delete)
2. Re-enroll: download a fresh provisioning key and run the enrollment command
3. Restart the connector service: `sudo systemctl restart zscaler-connector`

## Verification Steps
Monitor the connector status for 2 minutes. Should change:
CONNECTOR_DOWN → CONNECTOR_UP

## References
- https://help.zscaler.com/zpa/troubleshooting-app-connectors
- https://help.zscaler.com/zpa/app-connector-enrollment
```

---

## Quick troubleshooting

| Symptom | Most likely cause | Fix |
|---------|------------------|-----|
| `make doctor` shows rag-api FAIL | Models loading (wait 30s) or stale image | `docker compose build rag-api` |
| Qdrant shows [404] in doctor | Normal — Qdrant uses gRPC health | Ignore; check container status column |
| OpenWebUI "connection refused" | rag-api not healthy yet | Wait and retry; check `make logs` |
| Responses are generic | 0 chunks in Qdrant | `make ingest` (crawl first if needed) |
| 401 on API calls | Missing `Bearer ` prefix | Use `Authorization: Bearer zih-api` |
| Groq call shows Zscaler block page | ZCC SSL inspection intercept | Use Ollama or add bypass in ZIA |
| `make up` fails with "500 Internal Server Error" | Docker Desktop not running | Open Docker Desktop, wait for whale icon to be steady, then retry |
| `make up` shows 500 after Docker is open | WSL2 Linux engine crashed | Run `wsl --shutdown` (as Admin), quit and reopen Docker Desktop |
| `docker compose build rag-api` fails with "Read timed out" on patchright | Corporate network timeout on 47 MB package | `git pull` then retry — now uses `requirements-api.txt` (no patchright) |
| Upsert 408 after long embedding run | qdrant-client version mismatch | `git pull && make setup` then `python scripts/ingest.py --skip-embed` |
| `make ingest` fails with "408" immediately at startup (before embedding) | Docker stack not running | `make up`, wait 60s, then retry |
| `make crawl` or `make ingest` fails with "408 Request Timeout" on upsert | qdrant-client and the Qdrant server differ by more than one minor version | Match them: keep the `qdrant/qdrant` tag in `docker-compose.yml` on the same minor as `qdrant-client` in `requirements.txt` (both 1.18.x), then `docker compose pull qdrant && make up` |
| `make crawl` crashes with "Executable doesn't exist" | Playwright browser not downloaded | `python -m playwright install chromium` |
| `make crawl` fails with "libnspr4.so: cannot open shared object file" | Missing Chromium system libraries on Linux | `python -m playwright install-deps chromium` (requires root/sudo) |
| `make doctor` shows "manifest not found" but data exists | Data folder wrong case or path (`Data/` vs `data/`) | Rename to `data/` or set `DATA_DIR=/path/to/data` in `.env` |
| `playwright install` not recognized (Windows) | Scripts\ not in PATH | Use `python -m playwright install chromium` instead |

See [docs/OPERATIONS.md §7](docs/OPERATIONS.md#7-troubleshooting) for all error patterns.

---

## Documentation

| Document | Audience | Purpose |
|----------|----------|---------|
| [User Guide](docs/USER_GUIDE.md) | All users | RAG concepts, privacy guide, examples, glossary |
| [Operations Manual](docs/OPERATIONS.md) | Operators | Setup, config, knowledge base, troubleshooting, hardware |
| [Developer Guide](docs/DEVELOPER_GUIDE.md) | Developers | Architecture, API reference, dev setup, ADRs, roadmap |
| [CHANGELOG](CHANGELOG.md) | All | Release history |

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add pages, providers, and submit PRs.

Before your first PR:
```bash
pip install -e ".[dev]"   # installs dev deps (pytest, ruff, mypy, pre-commit)
pre-commit install         # install hooks
make ci                    # lint + typecheck + tests — must pass before PR
```

---

## Security

For vulnerability reports and data privacy guidance, see [SECURITY.md](SECURITY.md).

---

## Support

Run `make doctor` first. Then check [docs/OPERATIONS.md §7 Troubleshooting](docs/OPERATIONS.md). For bugs, open a [GitHub Issue](https://github.com/manavendrayadav/zscaler-incident-helper/issues) with the output of `make doctor`.

---

## Legal

This tool crawls publicly available Zscaler documentation (`help.zscaler.com`) for local indexing. Crawled content is stored locally and is not redistributed. Users are responsible for compliance with Zscaler's terms of service. The knowledge base is user-generated and is not included in this repository.

---

## License

MIT © 2026 Manavendra Yadav — see [LICENSE](LICENSE)
