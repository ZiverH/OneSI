import json
import logging
import os
import re
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

from ai import coexec
from ai.files import load_file
from ai.prompts import RETRY_INSTRUCTION, USER_INSTRUCTION, build_system_prompt
from ai.rules import document_text, load_rules, match
from ai.precheck import precheck
from ai.pricing import cost_usd
from ai.schema import STATUS_REJECTED, STATUS_REVIEW, DocAnalysis
from ai.scoring import combine

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

log = logging.getLogger("onesi.ai")


def _provider_module(provider: str):
    if provider == "claude":
        from ai.providers import claude
        return claude
    if provider == "gemini":
        from ai.providers import gemini
        return gemini
    if provider == "local":
        from ai.providers import local
        return local
    raise ValueError(f"Naməlum AI_PROVIDER: {provider}")


def _extract_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Cavabda JSON tapılmadı")
    return json.loads(text[start:end + 1])


def load_departments(path: str | Path | None = None) -> list[dict]:
    path = Path(path) if path else ROOT / "data" / "departments.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _failure(error: str, model: str, started: float, raw: str = "") -> dict:
    return {
        "doc_type": "digər", "sender": None, "doc_number": None, "doc_date": None,
        "subject": "", "deadline": None, "amount": None,
        "department_code": None, "reason_az": "Süni intellekt təhlili alınmadı (texniki xəta). Sənədi əl ilə yoxlayın.",
        "summary_az": "", "confidence": 0.0,
        "status": STATUS_REVIEW, "model_used": model,
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "raw_ai_json": raw, "error": error,
    }


def _rejected(reason: str, model: str, started: float, error: str | None = None) -> dict:
    res = _failure(error or reason, model, started)
    res.update(status=STATUS_REJECTED, reason_az=f"Sənəd rədd edildi: {reason}.", error=error,
               scoring={"review_reasons": [reason], "notes": []})
    return res


def _one_pass(file_path: str, departments: list[dict], provider: str, examples, model_override: str | None,
              threshold: float, started: float, effort: str | None = None) -> dict:
    """One model call (plus one retry on invalid JSON), checked against rules. Never raises."""
    model = model_override or provider
    raw = ""
    usage: dict = {}
    try:
        mod = _provider_module(provider)
        f = load_file(file_path)
        rules = load_rules()
        system = build_system_prompt(departments, rules.get("boundaries_az"), examples, parts=True)
        prompts = [USER_INSTRUCTION]
        last_error = ""
        for attempt in range(2):
            kw = {"model": model_override} if model_override else {}
            if effort and provider == "claude":
                kw["effort"] = effort
            out = mod.call(f, system, prompts, **kw)
            raw, model = out[0], out[1]
            for k, v in (out[2] if len(out) > 2 else {}).items():
                usage[k] = usage.get(k, 0) + v
            try:
                analysis = DocAnalysis.model_validate(_extract_json(raw))
                break
            except (ValueError, ValidationError) as e:
                last_error = str(e)[:500]
                log.warning("invalid AI JSON (attempt %d): %s", attempt + 1, last_error)
                prompts = [USER_INSTRUCTION, RETRY_INSTRUCTION.format(error=last_error)]
        else:
            return _with_usage(_failure(f"etibarsız JSON: {last_error}", model, started, raw), model, usage)
    except Exception as e:  # network / API / file errors must not crash the app
        log.exception("AI call failed")
        if "media_processing_failed" in str(e) or "not valid" in str(e):
            return _rejected("Fayl zədələnib, model onu aça bilmədi", model, started, f"{type(e).__name__}: {e}")
        return _with_usage(_failure(f"{type(e).__name__}: {e}", model, started, raw), model, usage)

    result = analysis.model_dump()
    result["confidence"] = max(0.0, min(1.0, result["confidence"]))
    codes = {d["code"] for d in departments}
    if result["department_code"] not in codes:
        result["reason_az"] = f"Model siyahıda olmayan şöbə qaytardı ({result['department_code']}). " + result["reason_az"]
        result["department_code"] = None
        result["confidence"] = 0.0

    result["confidence_alt"] = max(0.0, min(1.0, result.get("confidence_alt") or 0.0))
    text = document_text(file_path)
    rule = match(text, rules)
    result["co_departments"] = coexec.merge(result["department_code"], coexec.from_text(text, rules),
                                            result.get("co_departments") or [], codes)
    combine(result, rule, threshold, {d["code"]: d["name_az"] for d in departments},
            co_codes={c["code"] for c in result["co_departments"] if c["source"] == coexec.SOURCE_TEXT})

    if not result.get("relevant", True):
        if result["confidence"] < threshold:  # low confidence + "not ours" = junk
            result["status"] = STATUS_REJECTED
            result["scoring"]["review_reasons"] = ["Sənəd universitetin işinə aid deyil"]
            result["reason_az"] = "Sənəd rədd edildi: universitetin işinə aid deyil. " + result["reason_az"]
            result["department_code"] = None
            result["co_departments"] = []
        else:  # contradictory answer: let a person decide
            result["status"] = STATUS_REVIEW
            result["scoring"]["review_reasons"].append("Sİ sənədin universitetə aid olmadığını düşünür")

    result.update({"model_used": model, "raw_ai_json": raw, "error": None})
    return _with_usage(result, model, usage)


def _with_usage(result: dict, model: str, usage: dict) -> dict:
    result.update({
        "input_tokens": sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")) or None,
        "output_tokens": usage.get("output_tokens"),
        "cost_usd": cost_usd(model, usage),
        "usage": usage,
    })
    return result


def fast_model(provider: str) -> str | None:
    """Two-tier mode: a cheap model reads every document, the main model only re-reads the doubtful ones."""
    if provider != "claude":
        return None
    fast = (os.getenv("CLAUDE_FAST_MODEL") or "").strip()
    main = (os.getenv("CLAUDE_MODEL") or "claude-sonnet-5-5").strip()
    if not fast:
        return None
    # the same model can be both tiers: a quick read (CLAUDE_FAST_EFFORT) and a deeper one (CLAUDE_EFFORT)
    return fast if fast != main or _effort("CLAUDE_FAST_EFFORT") != _effort("CLAUDE_EFFORT") else None


def _effort(var: str) -> str | None:
    v = (os.getenv(var) or "").strip().lower()
    return v if v in ("low", "medium", "high", "xhigh", "max") else None


def _add(a, b):
    return (a or 0) + (b or 0) if (a is not None or b is not None) else None


def classify_document(file_path: str, departments: list[dict], provider: str | None = None,
                      examples: list[dict] | None = None) -> dict:
    """Analyze one document. Never raises: on any failure returns status=Yoxlamada, confidence=0.

    examples: operator corrections for similar documents, [{"text", "correct", "ai"}] (few-shot).
    With CLAUDE_FAST_MODEL set, the fast model goes first and CLAUDE_MODEL re-reads only what it would send to review."""
    from ai import mode
    provider = (provider or mode.get()).lower()
    threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.75"))
    started = time.perf_counter()
    reason = precheck(file_path)
    if reason:  # fake, empty or broken file: no AI call, no cost
        log.info("rejected before AI %s: %s", Path(file_path).name, reason)
        return _rejected(reason, "ilkin yoxlama", started)

    fast = fast_model(provider)
    result = _one_pass(file_path, departments, provider, examples, fast, threshold, started,
                       effort=_effort("CLAUDE_FAST_EFFORT") if fast else None)
    if fast and result["status"] == STATUS_REVIEW:
        first = result
        second = _one_pass(file_path, departments, provider, examples, None, threshold, started,
                           effort=_effort("CLAUDE_EFFORT"))
        if second.get("error") and not first.get("error"):
            result = first  # the strong model failed: keep the fast model's answer
            result.setdefault("scoring", {}).setdefault("notes", []).append("Güclü model cavab vermədi")
        else:
            result = second
        result["first_pass"] = {
            "model": first.get("model_used"), "department_code": first.get("department_code"),
            "confidence": first.get("confidence"), "review_reasons": (first.get("scoring") or {}).get("review_reasons") or [],
        }
        if result is second:
            a, b = first.get("model_used"), second.get("model_used")
            if a == b:  # same model, deeper second read
                a, b = f"{a} ({_effort('CLAUDE_FAST_EFFORT')})", f"{_effort('CLAUDE_EFFORT')}"
            result["model_used"] = f"{a} → {b}"
            for k in ("input_tokens", "output_tokens", "cost_usd"):
                result[k] = _add(first.get(k), second.get(k))
            if result.get("cost_usd") is not None:
                result["cost_usd"] = round(result["cost_usd"], 6)
        if result.get("scoring") is not None:
            result["scoring"]["first_pass"] = result["first_pass"]

    result["latency_ms"] = int((time.perf_counter() - started) * 1000)
    log.info("classified %s: %s conf=%.2f model=%s %dms tokens in=%s out=%s cost=$%s",
             Path(file_path).name, result.get("department_code"), result.get("confidence") or 0, result.get("model_used"),
             result["latency_ms"], result.get("input_tokens"), result.get("output_tokens"), result.get("cost_usd"))
    return result


def main(argv: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not argv:
        print("İstifadə: python -m ai.classifier <fayl> [<fayl> ...]")
        return
    departments = load_departments()
    for path in argv:
        res = classify_document(path, departments)
        res.pop("raw_ai_json", None)
        print(f"\n=== {path}")
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
