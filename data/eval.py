"""Evaluate classify_document against labels.

  python data/eval.py                          # labels from data/raw/labels.csv, files under data/raw/
  python data/eval.py --provider gemini --limit 20 --workers 4
  python data/eval.py --labels data/labels.csv --docs data/docs

Prints department / doc-type accuracy, share sent to manual review, accuracy among confident
answers, average latency and a department confusion matrix. Per-document results go to
data/eval_results_<provider>.csv (gitignored).
"""
import argparse
import csv
import os
import random
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ai.classifier import classify_document, load_departments  # noqa: E402
from ai.schema import STATUS_ROUTED  # noqa: E402


def read_labels(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [r for r in csv.DictReader(fh) if r.get("file_name")]


def pct(n: int, d: int) -> str:
    return f"{n / d * 100:5.1f}% ({n}/{d})" if d else "  —"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["claude", "gemini"], default=os.getenv("AI_PROVIDER", "claude"))
    ap.add_argument("--labels", default=str(ROOT / "data" / "raw" / "labels.csv"))
    ap.add_argument("--docs", default=str(ROOT / "data" / "raw"))
    ap.add_argument("--limit", type=int, default=0, help="random sample of N documents")
    ap.add_argument("--skip", type=int, default=0,
                    help="skip the first N of the shuffled order (documents already used for tuning)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--model", default=None, help="override CLAUDE_MODEL / GEMINI_MODEL, e.g. claude-haiku-5-5")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    if args.model:
        os.environ["GEMINI_MODEL" if args.provider == "gemini" else "CLAUDE_MODEL"] = args.model

    labels = read_labels(Path(args.labels))
    if not labels:
        sys.exit(f"{args.labels}: no labels. Run data/build_labels.py and fill executors.csv first.")
    if args.limit or args.skip:
        random.Random(args.seed).shuffle(labels)
        labels = labels[args.skip:]
        if args.limit:
            labels = labels[:args.limit]
    departments = load_departments()
    docs_root = Path(args.docs)

    def run(row):
        res = classify_document(str(docs_root / row["file_name"]), departments, provider=args.provider)
        return row, res

    started = time.perf_counter()
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i, (row, res) in enumerate(pool.map(run, labels), 1):
            results.append((row, res))
            ok = "✓" if res.get("department_code") == row["true_department_code"] else "✗"
            print(f"[{i}/{len(labels)}] {ok} {row['true_department_code']:>11} -> {str(res.get('department_code')):<11} "
                  f"{res.get('confidence', 0):.2f} {res['latency_ms']}ms  {row['file_name'][:70]}")

    n = len(results)
    dept_ok = sum(r["department_code"] == row["true_department_code"] for row, r in results)
    type_ok = sum(r["doc_type"] == row.get("true_doc_type") for row, r in results if row.get("true_doc_type"))
    typed = sum(1 for row, _ in results if row.get("true_doc_type"))
    review = [(row, r) for row, r in results if r["status"] != STATUS_ROUTED]
    confident = [(row, r) for row, r in results if r["status"] == STATUS_ROUTED]
    conf_ok = sum(r["department_code"] == row["true_department_code"] for row, r in confident)
    errors = sum(1 for _, r in results if r.get("error"))
    lat = [r["latency_ms"] for _, r in results if not r.get("error")]
    models = Counter(r["model_used"] for _, r in results)

    print("\n=== Nəticə / Results:", args.provider, dict(models))
    print(f"Department accuracy:          {pct(dept_ok, n)}")
    print(f"Doc type accuracy:            {pct(type_ok, typed)}")
    print(f"Sent to manual review:        {pct(len(review), n)}")
    print(f"Accuracy among confident:     {pct(conf_ok, len(confident))}")
    threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.75"))
    ai_only = [(row, r) for row, r in results if (r.get("scoring") or {}).get("llm", 0) >= threshold]
    if any(r.get("scoring") for _, r in results):
        ai_ok = sum(r["department_code"] == row["true_department_code"] for row, r in ai_only)
        print(f"  for comparison, AI alone:   review {pct(n - len(ai_only), n)}, "
              f"accuracy among confident {pct(ai_ok, len(ai_only))}")
        agree = sum(1 for _, r in results if (r.get("scoring") or {}).get("rule_agrees"))
        clash = sum(1 for _, r in results if (r.get("scoring") or {}).get("rule_code") and not r["scoring"].get("rule_agrees"))
        print(f"Rules agree / disagree:       {agree} / {clash}")
    print(f"AI errors:                    {errors}")
    print(f"Avg latency:                  {sum(lat) / len(lat) / 1000:.1f}s" if lat else "Avg latency: —")
    print(f"Wall time:                    {time.perf_counter() - started:.0f}s")
    costs = [r["cost_usd"] for _, r in results if r.get("cost_usd") is not None]
    if costs:
        tin = sum(r.get("input_tokens") or 0 for _, r in results)
        tout = sum(r.get("output_tokens") or 0 for _, r in results)
        cached = sum((r.get("usage") or {}).get("cache_read_input_tokens", 0) for _, r in results)
        print(f"Tokens in / out (cached):     {tin} / {tout} ({cached})")
        print(f"Cost:                         ${sum(costs):.4f} total, {sum(costs) / len(costs) * 100:.3f}¢ per document, "
              f"≈ ${sum(costs) / len(costs) * 1000:.2f} per 1000")

    confusion = defaultdict(Counter)
    for row, r in results:
        confusion[row["true_department_code"]][r["department_code"] or "—"] += 1
    cols = sorted({c for v in confusion.values() for c in v})
    print("\nConfusion (rows = true, cols = predicted):")
    print(f"{'':>12} " + " ".join(f"{c[:8]:>8}" for c in cols))
    for t in sorted(confusion):
        print(f"{t[:12]:>12} " + " ".join(f"{confusion[t][c] or '':>8}" for c in cols))

    out = ROOT / "data" / f"eval_results_{args.provider}{'_' + args.model if args.model else ''}.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file_name", "true_department_code", "pred_department_code", "true_doc_type", "pred_doc_type",
                    "confidence", "status", "latency_ms", "model_used", "error", "reason_az",
                    "llm_confidence", "alt_department_code", "alt_confidence", "rule_department_code", "review_reasons",
                    "input_tokens", "output_tokens", "cost_usd"])
        for row, r in results:
            s = r.get("scoring") or {}
            w.writerow([row["file_name"], row["true_department_code"], r["department_code"], row.get("true_doc_type"),
                        r["doc_type"], r["confidence"], r["status"], r["latency_ms"], r["model_used"], r.get("error"),
                        r["reason_az"], s.get("llm"), s.get("alt_code"), s.get("alt"), s.get("rule_code"),
                        "; ".join(s.get("review_reasons") or []),
                        r.get("input_tokens"), r.get("output_tokens"), r.get("cost_usd")])
    print(f"\nPer-document results: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
