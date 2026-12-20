"""Compare second-tier options on the documents the fast model doubts.

Phase 1: the fast model (Haiku, effort low) reads a labeled sample.
Phase 2: only the documents it would send to review are re-read by each candidate:
         Haiku with effort high, and Sonnet (the current second tier).
Prints accuracy, review share and cost for: no second tier / Haiku high / Sonnet.

    python data/tier_compare.py --limit 100 --estimate
    python data/tier_compare.py --limit 100
"""
import argparse
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from ai.classifier import _one_pass, load_departments  # noqa: E402
from ai.schema import STATUS_REVIEW, STATUS_ROUTED  # noqa: E402
from data.eval import read_labels  # noqa: E402

FAST = "claude-haiku-5-5"
STRONG = "claude-sonnet-5-5"


def run_pass(rows, model, effort, departments, docs_root, workers):
    os.environ["CLAUDE_FAST_MODEL"] = FAST
    if model == FAST:
        os.environ["CLAUDE_FAST_EFFORT"] = effort
    else:
        os.environ["CLAUDE_EFFORT"] = effort or ""

    def one(row):
        return _one_pass(str(docs_root / row["file_name"]), departments, "claude", None, model, 0.75, 0.0)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(one, rows))


def summary(name, rows, results):
    n = len(rows)
    ok = sum(r.get("department_code") == row["true_department_code"] for row, r in zip(rows, results))
    routed = [(row, r) for row, r in zip(rows, results) if r["status"] == STATUS_ROUTED]
    conf_ok = sum(r.get("department_code") == row["true_department_code"] for row, r in routed)
    cost = sum(r.get("cost_usd") or 0 for r in results)
    print(f"{name:<28} dept acc {ok}/{n} = {ok / n:5.1%}   review {n - len(routed)}/{n} = {(n - len(routed)) / n:5.1%}   "
          f"acc among auto {conf_ok}/{len(routed) or 1} = {conf_ok / (len(routed) or 1):5.1%}   cost ${cost:.4f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default=str(ROOT / "data" / "raw" / "labels.csv"))
    ap.add_argument("--docs", default=str(ROOT / "data" / "raw"))
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--estimate", action="store_true")
    args = ap.parse_args()

    labels = [r for r in read_labels(Path(args.labels)) if r["true_department_code"]]
    random.Random(args.seed).shuffle(labels)
    seen, rows = set(), []
    docs_root = Path(args.docs)
    for r in labels:  # one copy per identical file
        h = (docs_root / r["file_name"]).read_bytes()
        if h in seen:
            continue
        seen.add(h)
        rows.append(r)
        if len(rows) == args.limit:
            break
    if args.estimate:
        esc = 0.15 * len(rows)
        low = len(rows) * 0.0007
        print(f"{len(rows)} documents. Phase 1 Haiku low ≈ ${low:.2f}; ~{esc:.0f} doubtful: "
              f"Haiku high ≈ ${esc * 0.0015:.2f}, Sonnet ≈ ${esc * 0.015:.2f}; total ≈ ${low + esc * 0.0165:.2f} "
              f"(if 25% doubtful: ${len(rows) * (0.0007 + 0.25 * 0.0165):.2f})")
        return

    departments = load_departments()
    first = run_pass(rows, FAST, "low", departments, docs_root, args.workers)
    doubt = [i for i, r in enumerate(first) if r["status"] == STATUS_REVIEW]
    print(f"Phase 1: {len(rows)} docs, doubtful {len(doubt)}")
    sub = [rows[i] for i in doubt]
    high = run_pass(sub, FAST, "high", departments, docs_root, args.workers)
    son = run_pass(sub, STRONG, "", departments, docs_root, args.workers)

    def merged(second):
        out = list(first)
        for k, i in enumerate(doubt):
            r = dict(second[k])
            r["cost_usd"] = (first[i].get("cost_usd") or 0) + (r.get("cost_usd") or 0)
            if r.get("error"):
                r = first[i]
            out[i] = r
        return out

    print()
    summary("Haiku low only (→ review)", rows, first)
    summary("Haiku low → Haiku high", rows, merged(high))
    summary("Haiku low → Sonnet", rows, merged(son))
    print("\nDoubtful documents only:")
    for name, res in (("Haiku low", [first[i] for i in doubt]), ("Haiku high", high), ("Sonnet", son)):
        summary(name, sub, res)
    print("\nPer document (true | low | high | sonnet):")
    for k, i in enumerate(doubt):
        print(f"  {rows[i]['true_department_code']:<12} {first[i].get('department_code')!s:<12} "
              f"{high[k].get('department_code')!s:<12} {son[k].get('department_code')!s:<12} {rows[i]['file_name'][:60]}")


if __name__ == "__main__":
    main()
