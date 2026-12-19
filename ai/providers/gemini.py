import os

from ai.files import LoadedFile

_client = None


def _get_client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client()  # reads GEMINI_API_KEY
    return _client


def model_name() -> str:
    name = os.getenv("GEMINI_MODEL")
    if not name:
        raise RuntimeError("GEMINI_MODEL .env faylında göstərilməyib")
    return name


def call(f: LoadedFile, system, messages_text: list[str], model: str | None = None) -> tuple[str, str, dict]:
    if not isinstance(system, str):
        system = "".join(system)
    from google.genai import types

    parts = []
    if f.kind in ("pdf", "image"):
        parts.append(types.Part.from_bytes(data=f.data, mime_type=f.mime))
    else:
        parts.extend(types.Part.from_bytes(data=data, mime_type=mime) for data, mime in f.images)
        parts.append(f"<document>\n{f.text}\n</document>")
    parts.extend(messages_text)

    model = model or model_name()
    response = _get_client().models.generate_content(
        model=model,
        contents=parts,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
        ),
    )
    um = getattr(response, "usage_metadata", None)
    usage = {"input_tokens": getattr(um, "prompt_token_count", 0) or 0,
             "output_tokens": (getattr(um, "candidates_token_count", 0) or 0) + (getattr(um, "thoughts_token_count", 0) or 0)}
    return response.text or "", model, usage
