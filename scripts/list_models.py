"""
List the model IDs each configured provider currently serves for your API keys.

Static model lists in llm/*_provider.py go stale; run this to see what is really
available and update MODELS accordingly. Keys are read from .env and never printed.

Usage:
  python scripts/list_models.py
"""

import sys
from pathlib import Path

import httpx
from rich.console import Console

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import cfg  # noqa: E402

console = Console(highlight=False, emoji=False)

# provider -> (models URL, headers factory, key)
ENDPOINTS = {
    "groq": (
        "https://api.groq.com/openai/v1/models",
        lambda k: {"Authorization": f"Bearer {k}"},
        cfg.GROQ_API_KEY,
    ),
    "openai": (
        "https://api.openai.com/v1/models",
        lambda k: {"Authorization": f"Bearer {k}"},
        cfg.OPENAI_API_KEY,
    ),
    "anthropic": (
        "https://api.anthropic.com/v1/models?limit=100",
        lambda k: {"x-api-key": k, "anthropic-version": "2023-06-01"},
        cfg.ANTHROPIC_API_KEY,
    ),
    "openrouter": (
        "https://openrouter.ai/api/v1/models",
        lambda k: {"Authorization": f"Bearer {k}"},
        cfg.OPENROUTER_API_KEY,
    ),
}


def main() -> int:
    for name, (url, headers, key) in ENDPOINTS.items():
        if not key:
            console.print(f"[dim]{name}: no API key set — skipped[/dim]")
            continue
        try:
            resp = httpx.get(url, headers=headers(key), timeout=15)
            resp.raise_for_status()
            ids = sorted(m["id"] for m in resp.json()["data"])
        except Exception as e:
            console.print(f"[red]{name}: failed — {type(e).__name__}: {str(e)[:80]}[/red]")
            continue
        console.print(f"[bold]{name}[/bold] ({len(ids)} models)")
        # OpenRouter lists hundreds; show only a slice so the output stays readable
        for model_id in ids[:60]:
            console.print(f"  {model_id}")
        if len(ids) > 60:
            console.print(f"  ... and {len(ids) - 60} more")
    return 0


if __name__ == "__main__":
    sys.exit(main())
