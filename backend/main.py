import json
import logging
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, select, text

from backend.db import ROOT, Base, SessionLocal, engine
from backend.models import Department
from backend import mail_intake
from backend.routers import departments, documents, mail, stats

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
        db.commit()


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


@app.on_event("startup")
def _start_mail():
    mail_intake.start_poller()


@app.get("/health")
def health():
    return {"ok": True}
