"""Which AI reads documents: switchable at runtime from the UI (claude API or a local Ollama model)."""
import json
import os
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "data" / "ai_mode.json"
CHOICES = ("claude", "gemini", "local")


def get() -> str:
    try:
        p = json.loads(PATH.read_text(encoding="utf-8")).get("provider")
        if p in CHOICES:
            return p
    except Exception:
        pass
    return (os.getenv("AI_PROVIDER") or "claude").lower()


def set(provider: str) -> str:
    if provider not in CHOICES:
        raise ValueError(provider)
    PATH.write_text(json.dumps({"provider": provider}), encoding="utf-8")
    return provider
