"""Co-executors: departments that must also act on a document, besides the main one.

Two sources: the assignment sentence in the text ("X, Y bu əmrdən irəli gələn məsələləri həll etsin"),
which is reliable, and the AI's own suggestion. The main department is never a co-executor."""
import re

from ai.rules import load_rules, norm

ROLE_EXEC = "icra üçün"
ROLE_INFO = "məlumat üçün"
ROLES = (ROLE_EXEC, ROLE_INFO)
SOURCE_TEXT = "mətn"
SOURCE_AI = "Sİ"
SOURCE_OPERATOR = "operator"


def from_text(text: str, rules: dict | None = None) -> dict[str, str]:
    """{code: quoted sentence} for departments named in assignment sentences."""
    rules = rules or load_rules()
    triggers = [norm(t) for t in rules.get("assignment_triggers", [])]
    aliases = {code: [norm(a) for a in names] for code, names in rules.get("unit_aliases", {}).items()}
    ignore = [norm(x) for x in rules.get("assignment_ignore", [])]
    found: dict[str, str] = {}
    for sentence in re.split(r"(?<=[.;!?])\s+", re.sub(r"\s+", " ", text or "")):  # PDF lines break sentences
        s = norm(sentence)
        if not any(t in s for t in triggers) or any(x in s for x in ignore):
            continue
        for code, names in aliases.items():
            if code not in found and any(a in s for a in names):
                found[code] = sentence.strip()[:300]
    return found


def merge(main: str | None, text_found: dict[str, str], ai_list: list[dict], codes: set[str]) -> list[dict]:
    out: dict[str, dict] = {}
    for code, sentence in text_found.items():
        if code != main and code in codes:
            out[code] = {"code": code, "role": ROLE_EXEC, "source": SOURCE_TEXT,
                         "reason_az": f"Sənəddə tapşırılıb: «{sentence}»"}
    for item in ai_list or []:
        code = (item.get("code") or "").strip()
        if code == main or code not in codes or code in out:
            continue
        role = item.get("role") if item.get("role") in ROLES else ROLE_INFO
        out[code] = {"code": code, "role": role, "source": SOURCE_AI, "reason_az": (item.get("reason_az") or "")[:300]}
    return list(out.values())
