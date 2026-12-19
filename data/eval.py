"""Evaluate classify_document against labels.

  python data/eval.py                          # labels from data/raw/labels.csv, files under data/raw/
  python data/eval.py --provider gemini --limit 20 --workers 4
  python data/eval.py --labels data/labels.csv --docs data/docs

Prints department / doc-type accuracy, share sent to manual review, accuracy among confident
answers, average latency and a department confusion matrix. Per-document results go to
data/eval_results_<provider>.csv (gitignored).
"""
import argparse
import hashlib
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
    ap.add_argument("--all", action="store_true", help="every PDF/DOCX under --docs; metrics on the labeled ones only")
    ap.add_argument("--effort", default=None, help="CLAUDE_EFFORT (with --model: for that single model)")
    ap.add_argument("--fast-effort", default=None, help="CLAUDE_FAST_EFFORT for the fast model in two-tier mode")
    ap.add_argument("--estimate", action="store_true", help="print document count and expected cost, no AI calls")
    ap.add_argument("--model", default=None, help="override CLAUDE_MODEL / GEMINI_MODEL, e.g. claude-haiku-5-5")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    if args.model:
        os.environ["GEMINI_MODEL" if args.provider == "gemini" else "CLAUDE_MODEL"] = args.model
    if args.effort:
        os.environ["CLAUDE_EFFORT"] = args.effort
        if args.model:
            os.environ["CLAUDE_FAST_EFFORT"] = args.effort
    if args.fast_effort:
        os.environ["CLAUDE_FAST_EFFORT"] = args.fast_effort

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
    if args.all:
        known = {r["file_name"] for r in labels}
        extra = sorted(p.relative_to(docs_root).as_posix() for p in docs_root.rglob("*")
                       if p.suffix.lower() in (".pdf", ".docx") and not p.name.startswith(("~$", "."))
                       and p.relative_to(docs_root).as_posix() not in known)
        labels = labels + [{"file_name": f, "true_department_code": "", "true_doc_type": ""} for f in extra]

    # identical files are analyzed once (the app does the same): duplicates reuse the result at zero cost
    by_hash: dict[str, list[dict]] = {}
    for row in labels:
        by_hash.setdefault(hashlib.sha256((docs_root / row["file_name"]).read_bytes()).hexdigest(), []).append(row)
    unique = [rows[0] for rows in by_hash.values()]
    print(f"Documents: {len(labels)} ({sum(1 for r in labels if r['true_department_code'])} labeled), "
          f"unique by content: {len(unique)}, duplicates skipped: {len(labels) - len(unique)}")
    if args.estimate:
        from ai.classifier import fast_model
        fast = fast_model(args.provider)
        per_fast, per_main, share = 0.0011, 0.015, 0.15
        cost = len(unique) * (per_fast + share * per_main) if fast else len(unique) * per_main
        print(f"Expected cost: ≈ ${cost:.2f} ({'two-tier ' + fast + ' → ' + os.getenv('CLAUDE_MODEL', '') if fast else os.getenv('CLAUDE_MODEL', '')}); "
              f"upper bound if 25% escalate: ${len(unique) * (per_fast + 0.25 * per_main) if fast else cost:.2f}")
        return

    def run(row):
        res = classify_document(str(docs_root / row["file_name"]), departments, provider=args.provider)
        return row, res

    started = time.perf_counter()
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i, (row, res) in enumerate(pool.map(run, unique), 1):
            h = hashlib.sha256((docs_root / row["file_name"]).read_bytes()).hexdigest()
            for k, same in enumerate(by_hash[h]):
                results.append((same, res if k == 0 else {**res, "cost_usd": 0.0, "input_tokens": 0, "output_tokens": 0,
                                                          "usage": {}, "duplicate": True}))
            ok = "✓" if res.get("department_code") == row["true_department_code"] else "✗"
            print(f"[{i}/{len(unique)}] {ok} {row['true_department_code']:>11} -> {str(res.get('department_code')):<11} "
                  f"{res.get('confidence', 0):.2f} {res['latency_ms']}ms  {row['file_name'][:70]}")

    all_results = results
    results = [(row, r) for row, r in all_results if row["true_department_code"]]  # metrics: labeled only
    unlabeled = [r for row, r in all_results if not row["true_department_code"]]
    if unlabeled:
        print(f"\nUnlabeled documents: {len(unlabeled)} — status: {dict(Counter(r['status'] for r in unlabeled))}")
        print(f"  departments: {dict(Counter(r.get('department_code') or '—' for r in unlabeled).most_common())}")
    print("All documents by status:", dict(Counter(r["status"] for _, r in all_results)))
    two = sum(1 for _, r in all_results if r.get("first_pass"))
    if two:
        print(f"Re-read by the strong model:  {pct(two, len(all_results))}")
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
    results_for_cost = all_results
    costs = [r["cost_usd"] for _, r in results_for_cost if r.get("cost_usd") is not None]
    if costs:
        tin = sum(r.get("input_tokens") or 0 for _, r in results_for_cost)
        tout = sum(r.get("output_tokens") or 0 for _, r in results_for_cost)
        cached = sum((r.get("usage") or {}).get("cache_read_input_tokens", 0) for _, r in results_for_cost)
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
        for row, r in all_results:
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
