"""Keyword rules: a deterministic second opinion that checks the AI's department choice."""
import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT / "data" / "rules.json"


def norm(text: str) -> str:
    # Azerbaijani-aware lowercase: Python maps "İ" to "i̇" (with a combining dot)
    return text.replace("İ", "i").replace("I", "ı").lower()


@lru_cache(maxsize=1)
def load_rules(path: str = str(RULES_PATH)) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))  # tolerate BOM from Notepad
    data["keywords"] = {code: [norm(k) for k in kws] for code, kws in data.get("keywords", {}).items()}
    return data


def document_text(file_path: str) -> str:
    """Text layer of the document (empty for images and scanned PDFs)."""
    from ai.files import docx_to_text, sniff_pdf

    path = Path(file_path)
    try:
        if path.suffix.lower() == ".pdf" or sniff_pdf(path):
            from pypdf import PdfReader

            return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages[:10])
        if path.suffix.lower() == ".docx":
            return docx_to_text(path)
        if path.suffix.lower() == ".txt":
            return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""
    return ""


def match(text: str, rules: dict | None = None) -> dict:
    """Returns {"department": code|None, "hits": {code: [keywords]}}; a department only when it clearly wins."""
    rules = rules or load_rules()
    t = norm(text)
    hits = {code: [k for k in kws if k in t] for code, kws in rules["keywords"].items()}
    hits = {c: h for c, h in hits.items() if h}
    ranked = sorted(hits.items(), key=lambda kv: len(kv[1]), reverse=True)
    dept = None
    if ranked:
        top, top_hits = ranked[0]
        second = len(ranked[1][1]) if len(ranked) > 1 else 0
        if len(top_hits) >= rules.get("min_hits", 2) and len(top_hits) > second:
            dept = top
    return {"department": dept, "hits": hits}
