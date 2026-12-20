import os

import anthropic

from ai.files import LoadedFile, b64

_client = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(max_retries=2, timeout=120.0)
    return _client


def effort_for(model: str) -> str | None:
    """CLAUDE_FAST_EFFORT for the fast model, CLAUDE_EFFORT for the main one (low|medium|high). Empty = model default."""
    fast = (os.getenv("CLAUDE_FAST_MODEL") or "").strip()
    value = os.getenv("CLAUDE_FAST_EFFORT") if fast and model == fast else os.getenv("CLAUDE_EFFORT")
    value = (value or "").strip().lower()
    return value if value in ("low", "medium", "high", "xhigh", "max") else None


def model_name() -> str:
    return os.getenv("CLAUDE_MODEL") or "claude-sonnet-5-5"


def _system_blocks(system) -> list[dict]:
    parts = [system] if isinstance(system, str) else [p for p in system if p]
    blocks = [{"type": "text", "text": p} for p in parts]
    blocks[0]["cache_control"] = {"type": "ephemeral"}  # instructions + departments: identical for every document
    return blocks


def _image_block(data: bytes, mime: str) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64(data)}}


def _file_blocks(f: LoadedFile) -> list[dict]:
    if f.kind == "pdf":
        return [{"type": "document", "source": {"type": "base64", "media_type": f.mime, "data": f.b64}}]
    if f.kind == "image":
        return [_image_block(f.data, f.mime)]
    blocks = [_image_block(data, mime) for data, mime in f.images]
    blocks.append({"type": "text", "text": f"<document>\n{f.text}\n</document>"})
    return blocks


def call(f: LoadedFile, system, messages_text: list[str], model: str | None = None,
         effort: str | None = None) -> tuple[str, str, dict]:
    """Returns (raw_text, model_used, usage). system: str or [static, dynamic]; the static part is cached. messages_text[0] goes with the file; the rest are retry hints."""
    content = [*_file_blocks(f), {"type": "text", "text": messages_text[0]}]
    messages = [{"role": "user", "content": content}]
    for extra in messages_text[1:]:
        messages[0]["content"].append({"type": "text", "text": extra})

    model = model or model_name()
    kwargs = {}
    if model in ("claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1"):
        kwargs = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

    effort = effort or effort_for(model)
    if effort:
        kwargs["output_config"] = {"effort": effort}
    response = _get_client().beta.messages.create(
        model=model,
        max_tokens=4000,
        system=_system_blocks(system),
        messages=messages,
        **kwargs,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Model sorğunu rədd etdi (refusal)")
    text = "".join(b.text for b in response.content if b.type == "text")
    u = response.usage
    usage = {k: getattr(u, k, 0) or 0 for k in
             ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    return text, response.model, usage
