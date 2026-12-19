import json
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from backend.db import ROOT, Base, SessionLocal, engine
from backend.models import Department
from backend.routers import departments, documents, stats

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


Base.metadata.create_all(engine)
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


@app.get("/health")
def health():
    return {"ok": True}
