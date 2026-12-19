"""Free check of co-executor extraction from text (no AI): which departments the assignment sentences name.

  python data/coexec_eval.py        # summary by document group
  python data/coexec_eval.py -v     # every document with found departments
"""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ai.coexec import from_text  # noqa: E402
from ai.rules import document_text  # noqa: E402

labels = list(csv.DictReader(open(ROOT / "data" / "raw" / "labels.csv", encoding="utf-8-sig")))
verbose = "-v" in sys.argv
groups, with_co, main_in_list = Counter(), Counter(), 0
for row in labels:
    found = from_text(document_text(str(ROOT / "data" / "raw" / row["file_name"])))
    if not found:
        continue
    key = " + ".join(sorted(found))
    groups[key] += 1
    main = row["true_department_code"]
    main_in_list += main in found
    co = sorted(set(found) - {main})
    with_co[len(co)] += 1
    if verbose:
        print(f"{main:10} co={co}  {row['file_name'][-60:]}")
print(f"documents: {len(labels)}, with an assignment sentence: {sum(groups.values())}")
print("departments named:", dict(groups.most_common()))
print(f"labeled main department is among them: {main_in_list}/{sum(groups.values())}")
print("co-executors per document (besides the main one):", dict(sorted(with_co.items())))
