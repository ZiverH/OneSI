"""Local model through Ollama (free, documents never leave the machine). Text only: scans without a text layer are not read."""
import io
import os

from ai.files import LoadedFile


def model_name() -> str:
    return os.getenv("LOCAL_MODEL") or "qwen2.5:3b"


def _url() -> str:
    return (os.getenv("OLLAMA_URL") or "http://localhost:11434").rstrip("/")


def available() -> bool:
    try:
        import httpx

        tags = httpx.get(f"{_url()}/api/tags", timeout=2).json()
        return any(m.get("name") == model_name() for m in tags.get("models", []))
    except Exception:
        return False


def _text(f: LoadedFile) -> str:
    if f.kind == "text":
        return f.text
    if f.kind == "pdf":
        from pypdf import PdfReader

        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(f.data)).pages[:10])
    return ""


def call(f: LoadedFile, system, messages_text: list[str], model: str | None = None) -> tuple[str, str, dict]:
    if not isinstance(system, str):
        system = "".join(system)
    text = _text(f).strip()[:6000]
    if not text:
        raise RuntimeError("Lokal model skan və şəkilləri oxuya bilmir (mətn qatı yoxdur)")
    model = model or model_name()
    body = {
        "model": model, "stream": False, "format": "json",
        "options": {"num_ctx": 8192, "temperature": 0},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": f"<document>\n{text}\n</document>\n\n" + "\n\n".join(messages_text)}],
    }
    import httpx

    r = httpx.post(f"{_url()}/api/chat", json=body, timeout=600).json()
    if "error" in r:
        raise RuntimeError(r["error"])
    usage = {"input_tokens": r.get("prompt_eval_count", 0), "output_tokens": r.get("eval_count", 0)}
    return r["message"]["content"], f"{model} (lokal)", usage
