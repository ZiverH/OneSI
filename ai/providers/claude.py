import os

import anthropic

from ai.files import LoadedFile, b64

_client = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(max_retries=2, timeout=120.0)
    return _client


def model_name() -> str:
    return os.getenv("CLAUDE_MODEL") or "claude-sonnet-5-5"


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


def call(f: LoadedFile, system: str, messages_text: list[str]) -> tuple[str, str]:
    """Returns (raw_text, model_used). messages_text[0] goes with the file; the rest are retry hints."""
    content = [*_file_blocks(f), {"type": "text", "text": messages_text[0]}]
    messages = [{"role": "user", "content": content}]
    for extra in messages_text[1:]:
        messages[0]["content"].append({"type": "text", "text": extra})

    model = model_name()
    kwargs = {}
    if model in ("claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1"):
        kwargs = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

    response = _get_client().beta.messages.create(
        model=model,
        max_tokens=4000,
        system=system,
        messages=messages,
        **kwargs,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Model sorğunu rədd etdi (refusal)")
    text = "".join(b.text for b in response.content if b.type == "text")
    return text, response.model
