import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ai import mode
from ai.classifier import fast_model
from ai.providers import claude, local

router = APIRouter(prefix="/settings", tags=["settings"])


class ModeIn(BaseModel):
    provider: str


def _state() -> dict:
    fast = fast_model("claude")
    api = claude.model_name()
    return {
        "provider": mode.get(),
        "api_model": f"{fast} → {api}" if fast and fast != api else api,
        "local_model": local.model_name(),
        "local_available": local.available(),
    }


@router.get("/ai")
def get_mode():
    return _state()


@router.put("/ai")
def set_mode(body: ModeIn):
    if body.provider not in ("claude", "local"):
        raise HTTPException(400, "Naməlum rejim")
    if body.provider == "local" and not local.available():
        raise HTTPException(409, f"Lokal model ({local.model_name()}) işləmir: Ollama açıq deyil və ya model yüklənməyib.")
    mode.set(body.provider)
    return _state()
