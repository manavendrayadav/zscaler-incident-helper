import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")


class Config:
    # LLM providers
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    DEFAULT_PROVIDER: str = os.getenv("DEFAULT_PROVIDER", "groq")
    DEFAULT_MODEL: str = os.getenv("DEFAULT_MODEL", "llama-3.3-70b-versatile")

    # Qdrant
    QDRANT_HOST: str = os.getenv("QDRANT_HOST", "localhost")
    QDRANT_PORT: int = int(os.getenv("QDRANT_PORT", "6333"))
    COLLECTION_NAME: str = os.getenv("COLLECTION_NAME", "zscaler_docs")

    # Embeddings
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")
    EMBEDDING_DIM: int = int(os.getenv("EMBEDDING_DIM", "1024"))
    SPARSE_ENABLED: bool = os.getenv("SPARSE_ENABLED", "true").lower() == "true"

    # RAG tuning
    TOP_K: int = int(os.getenv("TOP_K", "5"))
    CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "1500"))
    CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "150"))

    # API
    API_KEY: str = os.getenv("API_KEY", "zih-api")
    ALLOWED_ORIGINS: list[str] = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

    # Refuse pasted logs unless the selected model is local (Ollama). Off by default
    # because the default provider is hosted. Screenshots are always local-only.
    LOGS_LOCAL_ONLY: bool = os.getenv("LOGS_LOCAL_ONLY", "false").lower() == "true"

    # RAG quality
    MIN_SCORE: float = float(os.getenv("MIN_SCORE", "0.3"))
    RERANKER_MODEL: str = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

    # Scope retrieval to ZIA/ZPA/ZDX when the question clearly names one (off by default;
    # measure with `make eval`). An explicit product_filter on the request always wins.
    AUTO_PRODUCT_ROUTING: bool = os.getenv("AUTO_PRODUCT_ROUTING", "false").lower() == "true"

    # Contextual retrieval (opt-in via `ingest.py --contextual`); blank = use DEFAULT_*
    CONTEXT_PROVIDER: str = os.getenv("CONTEXT_PROVIDER", "")
    CONTEXT_MODEL: str = os.getenv("CONTEXT_MODEL", "")
    CONTEXT_WORKERS: int = int(os.getenv("CONTEXT_WORKERS", "4"))

    # Crawl4AI Docker service
    CRAWL4AI_BASE_URL: str = os.getenv("CRAWL4AI_BASE_URL", "http://localhost:11235")

    # Data paths — override DATA_DIR in .env to use a different location
    DATA_DIR: Path = Path(os.getenv("DATA_DIR", str(Path(__file__).parent / "data")))
    RAW_DIR: Path = DATA_DIR / "raw"
    MANIFEST_FILE: Path = DATA_DIR / "crawl_manifest.json"

    def __init__(self):
        self.RAW_DIR.mkdir(parents=True, exist_ok=True)


cfg = Config()
