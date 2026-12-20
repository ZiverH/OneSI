import json
import logging
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, select, text

from backend.db import ROOT, Base, SessionLocal, engine
from backend.models import Department
from backend import mail_intake, staff
from backend.routers import departments, documents, mail, people, settings, stats

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def seed_departments():
    data = json.loads((ROOT / "data" / "departments.json").read_text(encoding="utf-8"))
    with SessionLocal() as db:
        existing = {d.code: d for d in db.scalars(select(Department))}
        for row in data:
            d = existing.get(row["code"]) or Department(code=row["code"])
            for field in ("name_az", "description_az", "responsible_name", "responsible_contact"):
                setattr(d, field, row.get(field))
            db.add(d)
        db.flush()
        retire_departments(db, {row["code"] for row in data})
        db.commit()


# codes removed from departments.json -> where their documents move (structure from the real staff list)
RETIRED = {"TELEBE": "TEHSIL_SENED"}


def retire_departments(db, keep: set[str]):
    from backend.models import Correction, Document, DocumentDepartment, History
    by_code = {d.code: d for d in db.scalars(select(Department))}
    for code, target_code in RETIRED.items():
        old, target = by_code.get(code), by_code.get(target_code)
        if not old or code in keep or not target:
            continue
        for doc in db.scalars(select(Document).where(Document.department_id == old.id)):
            doc.department_id = target.id
            db.add(History(document_id=doc.id, actor="sistem", action="Şöbə strukturu yeniləndi",
                           old_value=old.name_az, new_value=target.name_az))
        for doc in db.scalars(select(Document).where(Document.ai_department_id == old.id)):
            doc.ai_department_id = target.id
        for c in db.scalars(select(Correction).where(Correction.ai_department_id == old.id)):
            c.ai_department_id = target.id
        for c in db.scalars(select(Correction).where(Correction.correct_department_id == old.id)):
            c.correct_department_id = target.id
        for link in db.scalars(select(DocumentDepartment).where(DocumentDepartment.department_id == old.id)):
            doc = db.get(Document, link.document_id)
            taken = {l.department_id for l in doc.co_links} | {doc.department_id}
            if target.id in taken:
                db.delete(link)
            else:
                link.department_id = target.id
        db.flush()
        db.delete(old)
        logging.getLogger("onesi").info("department %s retired, documents moved to %s", code, target_code)


def add_missing_columns():
    """create_all does not alter existing tables; add new nullable columns by hand (sqlite and postgres)."""
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have and col.nullable:
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {col.type.compile(engine.dialect)}'))


def backfill_hashes():
    """Documents stored before duplicate detection get their file hash once."""
    import hashlib

    from backend.models import Document
    with SessionLocal() as db:
        for doc in db.scalars(select(Document).where(Document.file_sha256.is_(None))):
            p = Path(doc.file_path) if Path(doc.file_path).is_absolute() else ROOT / doc.file_path
            if p.exists():
                doc.file_sha256 = hashlib.sha256(p.read_bytes()).hexdigest()
        db.commit()


Base.metadata.create_all(engine)
add_missing_columns()
backfill_hashes()
seed_departments()
staff.seed_users(SessionLocal)

app = FastAPI(title="OneSI API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(documents.router)
app.include_router(departments.router)
app.include_router(stats.router)
app.include_router(mail.router)
app.include_router(people.router)
app.include_router(settings.router)


@app.on_event("startup")
def _start_mail():
    mail_intake.start_poller()


@app.get("/health")
def health():
    return {"ok": True}
