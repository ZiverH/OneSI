"""Employees: from data/raw/staff/employees.csv (real list, not in git) or data/demo_users.json.

Heads (who receives «İcra üçün» first in a department) come from data/raw/staff/heads.csv, taken from the archive cards;
the rector is the head of REKTORLUQ, Sənədlər şöbəsi staff are registrars."""
import csv
import json

from sqlalchemy import select

from backend.db import ROOT
from backend.models import Department, User

STAFF = ROOT / "data" / "raw" / "staff"


def _key(name: str) -> str:
    return " ".join(name.split()).lower().replace("ü", "u")


def _rows() -> list[dict]:
    path = STAFF / "employees.csv"
    if not path.exists():
        return json.loads((ROOT / "data" / "demo_users.json").read_text(encoding="utf-8"))
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = [{"full_name": f"{r['ad'].strip()} {r['soyad'].strip()}", "unit_name": r["bolme"].strip()}
                for r in csv.DictReader(fh)]
    heads = STAFF / "heads.csv"
    if heads.exists():
        with heads.open(encoding="utf-8-sig", newline="") as fh:
            for h in csv.DictReader(fh):
                role = {"REKTORLUQ": "rector", "MURACIET": "registrar"}.get(h["department_code"], "head")
                hit = [r for r in rows if _key(r["full_name"]) == _key(h["person"])]
                if hit:
                    for r in hit:
                        if r["unit_name"] == h["unit_name"] or len(hit) == 1:
                            r["role"], r["unit_name"] = role, h["unit_name"]
                else:
                    rows.append({"full_name": h["person"], "unit_name": h["unit_name"], "role": role})
    return rows


def seed_users(db_factory):
    with db_factory() as db:
        if db.scalar(select(User.id).limit(1)):
            return
        unit_dept = {}
        for d in json.loads((ROOT / "data" / "departments.json").read_text(encoding="utf-8")):
            for u in d.get("units", []):
                unit_dept[u.lower()] = d["code"]
        ids = {d.code: d.id for d in db.scalars(select(Department))}
        seen = set()
        for r in _rows():
            code = unit_dept.get((r.get("unit_name") or "").lower())
            role = r.get("role") or ("registrar" if code == "MURACIET" else "employee")
            key = (_key(r["full_name"]), r.get("unit_name"))
            if key in seen:
                continue
            seen.add(key)
            db.add(User(full_name=r["full_name"], unit_name=r.get("unit_name"), role=role,
                        department_id=ids.get(code)))
        db.commit()
