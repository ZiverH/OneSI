"""Build ground-truth labels from the document-management cards in data/raw/.

Each leaf folder holds the incoming document plus its registration card (qnv.docx,
dms.bsu.edu.az_*.pdf or another file with "Qeydiyyat məlumatları" + "Əməliyyat tarixçəsi").
The card's history shows who the document went to "İcra üçün" — that is the real routing.

Outputs (all under data/raw/, gitignored because they contain real names):
  cards.csv      one row per document: input file, category, kind, topic, executors
  executors.csv  executor / kind frequency table — fill `department_code` by hand
  labels.csv     file_name,true_department_code,true_doc_type (only rows whose executor/kind is mapped)

Run:  python data/build_labels.py
Re-run after filling executors.csv to regenerate labels.csv (existing mappings are kept).
The real performer wins over the first executor: if data/raw/staff/employees.csv (ad,soyad,bolme) is present,
the deepest person in the "İcra üçün" chain whose unit is listed in departments.json "units" gives the label;
data/raw/staff/inferred.csv (person,department_code,note) covers people missing from the staff list.
Rows with key "mövzu:<text>" are topic rules: documents whose path/topic/short content contains <text>
get that department regardless of executor (e.g. "mövzu:akademik məzuniyyət,TELEBE").
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ai.files import docx_to_text, sniff_pdf  # noqa: E402

RAW = ROOT / "data" / "raw"
WORD = re.compile(r"^[A-Za-zÇçƏəĞğIıİiÖöŞşÜü'-]+$")

DOC_TYPE_BY_CATEGORY = {
    "ərizələr": "ərizə",
    "əmr": "əmr",
    "əmrlər": "əmr",
    "təqdimatlar": "rəsmi məktub",
    "xidməti məlumat": "rəsmi məktub",
}
DOC_TYPE_BY_APPEAL = {"ərizə": "ərizə", "şikayət": "şikayət", "sorğu": "sorğu", "təklif": "digər"}


def file_text(path: Path) -> str:
    try:
        if sniff_pdf(path):
            from pypdf import PdfReader
            return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
        if path.suffix.lower() == ".docx":
            return docx_to_text(path)
    except Exception as e:
        print(f"  ! cannot read {path.relative_to(RAW)}: {e}")
    return ""


def is_card(path: Path, text: str) -> bool:
    name = path.name.lower()
    if name.startswith("dms.bsu.edu.az") or path.stem.lower() == "qnv":
        return True
    return "Qeydiyyat məlumatları" in text and "Əməliyyat tarixçəsi" in text


def _field(text: str, label: str) -> str:
    m = re.search(re.escape(label) + r"[ \t|]*([^\n]*)", text)
    if not m:
        return ""
    v = m.group(1).split("|")[0]
    v = re.split(r"\s(Vərəq sayı|Nüsxə sayı|Müraciətçilərin|Qeydiyyat tarixi|Sənədin statusu)", v)[0]
    return v.strip(" /|\t")


def executors(text: str) -> list[str]:
    flat = re.sub(r"[|\n\r\t]+", " ", text)
    out = []
    for m in re.finditer(r"İcra üçün", flat):
        before = flat[max(0, m.start() - 120):m.start()]
        if before.rstrip().endswith("qaydası"):
            continue
        words = [w for w in before.split() if WORD.match(w)]
        if len(words) >= 2:
            name = f"{words[-2]} {words[-1]}"
            if not out or out[-1] != name:
                out.append(name)
    return out


def parse_card(text: str) -> dict:
    cat = re.search(r"Bakı Dövlət Universiteti[ \t]*\n\s*([^\n|]+)", text)
    short = re.search(r"Sənədin qısa məzmunu[ \t|]*\n\s*([^\n]+)", text)
    short_v = short.group(1).split("|")[0].strip() if short else ""
    if short_v.startswith(("Qoşma sənəd", "Cavab sənədi", "Əməliyyat")):
        short_v = ""
    return {
        "category": cat.group(1).strip() if cat else "",
        "reg_no": _field(text, "Qeydiyyat nömrəsi").split(" ")[0],
        "kind": _field(text, "Sənədin növü"),
        "appeal_kind": _field(text, "Müraciətin növü"),
        "topic": _field(text, "Mövzu"),
        "short_content": short_v,
        "executors": executors(text),
    }


def pair(inputs: list[Path], cards: list[Path]) -> list[tuple[Path, Path]]:
    if len(inputs) == 1 and len(cards) == 1:
        return [(inputs[0], cards[0])]
    pairs = []
    for c in cards:
        match = [i for i in inputs if i.stem.lower().startswith(c.stem.lower())]
        if len(match) == 1:
            pairs.append((match[0], c))
    return pairs


def doc_type_for(card: dict) -> str:
    appeal = card["appeal_kind"].lower()
    if appeal in DOC_TYPE_BY_APPEAL:
        return DOC_TYPE_BY_APPEAL[appeal]
    return DOC_TYPE_BY_CATEGORY.get(card["category"].lower(), "digər")


def load_mapping(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {r["key"]: r["department_code"].strip() for r in csv.DictReader(fh) if r.get("department_code", "").strip()}


def _norm(name: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFC", " ".join(name.split()).lower()).replace("ü", "u").replace("i̇", "i")


def load_staff() -> dict[str, str]:
    """person (normalized) -> department code, from the staff list and the inferred list."""
    import json
    unit_code = {}
    for d in json.loads((ROOT / "data" / "departments.json").read_text(encoding="utf-8")):
        for u in d.get("units", []):
            unit_code[u.lower()] = d["code"]
    staff, path = {}, RAW / "staff" / "employees.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                code = unit_code.get(r["bolme"].strip().lower())
                if code:
                    staff.setdefault(_norm(f"{r['ad']} {r['soyad']}"), code)
    path = RAW / "staff" / "inferred.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                staff[_norm(r["person"])] = r["department_code"].strip()
    return staff


def performer_code(executors: str, staff: dict[str, str]) -> str:
    """Code of the deepest forwarded person (not the first executor) whose unit is known."""
    chain = [x.strip() for x in executors.split(">") if x.strip()]
    for person in reversed(chain[1:]):
        if _norm(person) in staff:
            return staff[_norm(person)]
    return ""


def main():
    if not RAW.exists():
        sys.exit("data/raw/ tapılmadı")
    rows, unpaired = [], []
    leaf_dirs = sorted({p.parent for p in RAW.rglob("*") if p.is_file() and p.suffix.lower() in (".pdf", ".docx")})
    for d in leaf_dirs:
        files = [p for p in d.iterdir() if p.is_file() and p.suffix.lower() in (".pdf", ".docx")]
        texts = {p: file_text(p) for p in files}
        cards = [p for p in files if is_card(p, texts[p])]
        inputs = [p for p in files if p not in cards]
        pairs = pair(inputs, cards)
        if not pairs:
            unpaired.append(d)
        for inp, card_path in pairs:
            c = parse_card(texts[card_path])
            rows.append({
                "file_name": inp.relative_to(RAW).as_posix(),
                "card_file": card_path.relative_to(RAW).as_posix(),
                "category": c["category"],
                "reg_no": c["reg_no"],
                "kind": c["kind"],
                "appeal_kind": c["appeal_kind"],
                "topic": c["topic"],
                "short_content": c["short_content"],
                "first_executor": c["executors"][0] if c["executors"] else "",
                "executors": " > ".join(c["executors"]),
                "true_doc_type": doc_type_for(c),
            })

    with (RAW / "cards.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # routing key: first executor, else "növ:<kind>" (e.g. orders without İcra üçün)
    for r in rows:
        r["key"] = r["first_executor"] or (f"növ:{r['kind']}" if r["kind"] else f"kateqoriya:{r['category']}")

    exec_path = RAW / "executors.csv"
    mapping = load_mapping(exec_path)
    # "mövzu:<text>" rules override the executor: matched in file path, topic or short content
    topic_rules = {k[len("mövzu:"):].lower(): v for k, v in mapping.items() if k.startswith("mövzu:")}
    for r in rows:
        haystack = f"{r['file_name']} {r['topic']} {r['short_content']}".lower()
        for needle in topic_rules:
            if needle in haystack:
                r["key"] = f"mövzu:{needle}"
                break
    mapping.update({f"mövzu:{k}": v for k, v in topic_rules.items()})
    counts = Counter(r["key"] for r in rows)
    samples = defaultdict(list)
    for r in rows:
        s = r["short_content"] or r["topic"]
        if s and len(samples[r["key"]]) < 3:
            samples[r["key"]].append(s[:80])
    with exec_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["key", "count", "sample_topics", "department_code"])
        for key, n in counts.most_common():
            w.writerow([key, n, " || ".join(samples[key]), mapping.get(key, "")])
        for needle, code in topic_rules.items():
            if f"mövzu:{needle}" not in counts:
                w.writerow([f"mövzu:{needle}", 0, "", code])

    staff = load_staff()
    by_chain = 0
    for r in rows:
        code = "" if r["key"].startswith("mövzu:") else performer_code(r["executors"], staff)
        by_chain += bool(code)
        r["label"] = code or mapping.get(r["key"], "")
    labeled = [r for r in rows if r["label"]]
    with (RAW / "labels.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file_name", "true_department_code", "true_doc_type"])
        for r in labeled:
            w.writerow([r["file_name"], r["label"], r["true_doc_type"]])

    print(f"folders: {len(leaf_dirs)}, documents paired: {len(rows)}, unpaired folders: {len(unpaired)}")
    for d in unpaired[:10]:
        print("  unpaired:", d.relative_to(RAW))
    print(f"categories: {dict(Counter(r['category'] for r in rows))}")
    print(f"doc types:  {dict(Counter(r['true_doc_type'] for r in rows))}")
    print(f"routing keys: {len(counts)} (with executor: {sum(1 for r in rows if r['first_executor'])} docs)")
    print(f"staff list: {len(staff)} people mapped to departments; label taken from the forwarding chain: {by_chain} docs")
    print(f"labels: {dict(Counter(r['label'] for r in labeled).most_common())}")
    print(f"labeled: {len(labeled)} / {len(rows)}  -> fill department_code in data/raw/executors.csv and re-run")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
