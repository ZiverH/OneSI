"""Checks data/rules.json against labeled documents. Free: no AI calls.

    python data/rules_eval.py [--labels data/raw/labels.csv] [--docs data/raw] [-v]
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ai.rules import document_text, match  # noqa: E402


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default=str(ROOT / "data" / "raw" / "labels.csv"))
    ap.add_argument("--docs", default=str(ROOT / "data" / "raw"))
    ap.add_argument("-v", action="store_true", help="print every wrong verdict")
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.labels, encoding="utf-8-sig")))
    verdicts, correct, no_text = 0, 0, 0
    per = Counter()
    wrong = []
    for r in rows:
        text = document_text(str(Path(a.docs) / r["file_name"]))
        if len(text.strip()) < 50:
            no_text += 1
            continue
        m = match(text)
        if not m["department"]:
            continue
        verdicts += 1
        ok = m["department"] == r["true_department_code"]
        correct += ok
        per[(r["true_department_code"], ok)] += 1
        if not ok:
            wrong.append((r["file_name"], r["true_department_code"], m["department"], m["hits"]))

    n = len(rows)
    print(f"documents: {n}, without text layer (scans/images): {no_text}")
    print(f"rule gave a verdict: {verdicts} ({verdicts / max(n, 1):.0%})")
    print(f"verdict correct:     {correct}/{verdicts} ({correct / max(verdicts, 1):.0%})")
    for code in sorted({c for c, _ in per}):
        print(f"  {code:11s} correct {per[(code, True)]:3d}  wrong {per[(code, False)]:3d}")
    if a.v:
        for f, t, p, h in wrong:
            print(f"✗ {t} -> {p}  {f[-60:]}\n    {h}")


if __name__ == "__main__":
    main()
