"""Final confidence = AI confidence checked against keyword rules, the AI's runner-up and readability."""
import os

RULE_BONUS = float(os.getenv("RULE_BONUS", "0.10"))  # when rules independently pick the same department
MIN_MARGIN = float(os.getenv("MIN_MARGIN", "0.20"))  # top-1 minus top-2 below this -> manual review


def combine(result: dict, rule: dict, threshold: float, names: dict[str, str], co_codes: set | None = None) -> dict:
    """Mutates result: sets confidence (final), status and a "scoring" breakdown with reasons in Azerbaijani."""
    from ai.schema import STATUS_REVIEW, STATUS_ROUTED

    code = result.get("department_code")
    llm = float(result.get("confidence") or 0.0)
    alt = result.get("department_code_alt")
    alt_conf = float(result.get("confidence_alt") or 0.0)
    if alt == code or alt not in names:
        alt, alt_conf = None, 0.0
    rule_dept = rule.get("department")
    hits = rule.get("hits", {})
    readable = bool(result.get("readable", True))

    final = llm
    review = []
    notes = []
    if not code:
        review.append("Sİ siyahıdan şöbə seçə bilmədi")
    if rule_dept and code and rule_dept == code:
        final = min(1.0, llm + RULE_BONUS)
        notes.append(f"Açar sözlər Sİ ilə razıdır: {', '.join(hits.get(code, []))} (+{round(RULE_BONUS * 100)}%)")
    elif rule_dept and code:
        review.append(f"Açar sözlər başqa şöbə göstərir: {names.get(rule_dept, rule_dept)} "
                      f"({', '.join(hits.get(rule_dept, []))})")
    else:
        notes.append("Açar sözlər üzrə qərar yoxdur")
    co_codes = co_codes or set()
    if alt and alt in co_codes and llm - alt_conf < MIN_MARGIN:
        notes.append(f"İkinci variant ({names.get(alt, alt)}) sənəddə həmicraçı kimi göstərilib — o da sənədi alacaq")
    elif alt and llm - alt_conf < MIN_MARGIN:
        review.append(f"Sİ iki şöbə arasında tərəddüd edir: {names.get(code, code)} {round(llm * 100)}% / "
                      f"{names.get(alt, alt)} {round(alt_conf * 100)}%")
    if not readable:
        review.append("Sənəd yaxşı oxunmur")
    if final < threshold:
        review.append(f"Əminlik həddən aşağıdır ({round(final * 100)}% < {round(threshold * 100)}%)")

    result["confidence"] = round(final, 3)
    result["status"] = STATUS_REVIEW if review else STATUS_ROUTED
    result["scoring"] = {
        "llm": llm, "alt_code": alt, "alt_name": names.get(alt), "alt": alt_conf,
        "rule_code": rule_dept, "rule_name": names.get(rule_dept), "rule_agrees": bool(rule_dept and rule_dept == code),
        "rule_hits": hits, "readable": readable, "final": result["confidence"],
        "threshold": threshold, "review_reasons": review, "notes": notes,
    }
    return result
