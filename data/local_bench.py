"""Time a local model (Ollama) on real archive documents with the same prompt the API models get.

    python data/local_bench.py --models qwen2.5:3b qwen2.5:7b --n 4

Ollama reports how long it spent reading the prompt and writing the answer; the
second document is faster because the identical system prompt stays cached.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai.classifier import _extract_json, load_departments  # noqa: E402
from ai.prompts import USER_INSTRUCTION, build_system_prompt  # noqa: E402
from ai.rules import document_text, load_rules  # noqa: E402
from data.eval import read_labels  # noqa: E402

URL = "http://localhost:11434/api/chat"


def pick(labels, docs_root, n, seed):
    """Text documents from different departments, short and long."""
    rng = random.Random(seed)
    rng.shuffle(labels)
    out, codes = [], set()
    for r in labels:
        if not r["true_department_code"] or r["true_department_code"] in codes:
            continue
        text = document_text(str(docs_root / r["file_name"]))
        if len(text.strip()) < 200:
            continue  # scans need OCR first; timed separately
        out.append((r, text[:6000]))
        codes.add(r["true_department_code"])
        if len(out) == n:
            break
    return out


def run(model, system, text):
    body = {
        "model": model, "stream": False, "format": "json",
        "options": {"num_ctx": 8192, "temperature": 0},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": f"<document>\n{text}\n</document>\n\n{USER_INSTRUCTION}"}],
    }
    t = time.perf_counter()
    r = httpx.post(URL, json=body, timeout=1800).json()
    wall = time.perf_counter() - t
    if "error" in r:
        raise RuntimeError(r["error"])
    return r, wall


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["qwen2.5:3b"])
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--labels", default=str(ROOT / "data" / "raw" / "labels.csv"))
    ap.add_argument("--docs", default=str(ROOT / "data" / "raw"))
    args = ap.parse_args()

    rules = load_rules()
    system = build_system_prompt(load_departments(), rules.get("boundaries_az"))
    docs = pick(read_labels(Path(args.labels)), Path(args.docs), args.n, args.seed)
    print(f"{len(docs)} documents, system prompt {len(system)} chars\n")
    print(f"{'model':<12} {'doc':<34} {'in tok':>6} {'read s':>7} {'out tok':>7} {'write s':>7} {'total s':>7}  dept")
    for model in args.models:
        totals = []
        for k, (row, text) in enumerate(docs):
            try:
                r, wall = run(model, system, text)
            except Exception as e:  # noqa: BLE001
                print(f"{model:<12} {row['file_name'][-34:]:<34} error: {e}")
                continue
            pe, pd = r.get("prompt_eval_count", 0), r.get("prompt_eval_duration", 0) / 1e9
            ec, ed = r.get("eval_count", 0), r.get("eval_duration", 0) / 1e9
            try:
                code = _extract_json(r["message"]["content"]).get("department_code")
            except Exception:  # noqa: BLE001
                code = "bad JSON"
            mark = "✓" if code == row["true_department_code"] else "✗"
            print(f"{model:<12} {row['file_name'][-34:]:<34} {pe:>6} {pd:>7.1f} {ec:>7} {ed:>7.1f} {wall:>7.1f}  "
                  f"{mark} {code} (true {row['true_department_code']})", flush=True)
            if k:
                totals.append(wall)
        if totals:
            print(f"{model:<12} average after the first document: {sum(totals) / len(totals):.1f} s\n")


if __name__ == "__main__":
    main()
