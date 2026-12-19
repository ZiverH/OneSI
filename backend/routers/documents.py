import mimetypes
import os
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.classifier import classify_document
from ai.files import SUPPORTED, docx_to_text, sniff_pdf
from ai.schema import STATUS_RECEIVED, STATUS_ROUTED, STATUSES
from backend.db import ROOT, get_db
from backend.models import Correction, Department, Document, History
from backend.serializers import dept_full, document_out, history_out, is_overdue

router = APIRouter(prefix="/documents")

UPLOAD_DIR = ROOT / (os.getenv("UPLOAD_DIR") or "uploads")
ACTOR_AI = "Süni intellekt"
ACTOR_OPERATOR = "Operator"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class ReviewIn(BaseModel):
    department_id: int
    comment: Optional[str] = None


class StatusIn(BaseModel):
    status: str


def _get(db: Session, doc_id: int) -> Document:
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Sənəd tapılmadı")
    return doc


def _parse_date(v) -> date | None:
    try:
        return date.fromisoformat(v) if v else None
    except (TypeError, ValueError):
        return None


def _log(db: Session, doc: Document, actor: str, action: str, old=None, new=None):
    db.add(History(document_id=doc.id, actor=actor, action=action,
                   old_value=None if old is None else str(old), new_value=None if new is None else str(new)))


@router.post("/upload")
def upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    name = Path(file.filename or "sened").name
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED:
        raise HTTPException(400, f"Dəstəklənməyən fayl növü: {ext or '?'} (PDF, JPG, PNG, DOCX)")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    stored.write_bytes(file.file.read())

    if sniff_pdf(stored):
        mime = "application/pdf"
    elif ext == ".docx":
        mime = DOCX_MIME
    else:
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    doc = Document(file_path=str(stored.relative_to(ROOT)), original_name=name, mime=mime, status=STATUS_RECEIVED)
    db.add(doc)
    db.flush()
    _log(db, doc, ACTOR_OPERATOR, "Sənəd yükləndi", None, STATUS_RECEIVED)
    db.commit()

    departments = [dept_full(d) for d in db.scalars(select(Department).order_by(Department.id))]
    by_code = {d["code"]: d["id"] for d in departments}
    res = classify_document(str(stored), departments)

    dept_id = by_code.get(res.get("department_code"))
    doc.doc_type = res.get("doc_type")
    doc.sender = res.get("sender")
    doc.doc_number = res.get("doc_number")
    doc.doc_date = _parse_date(res.get("doc_date"))
    doc.subject = res.get("subject")
    doc.deadline = _parse_date(res.get("deadline"))
    doc.amount = res.get("amount")
    doc.summary_az = res.get("summary_az")
    doc.ai_department_id = dept_id
    doc.department_id = dept_id
    doc.ai_reason_az = res.get("reason_az")
    doc.confidence = res.get("confidence")
    doc.model_used = res.get("model_used")
    doc.latency_ms = res.get("latency_ms")
    doc.error = res.get("error")
    doc.raw_ai_json = res.get("raw_ai_json")
    doc.status = res["status"]

    code = res.get("department_code") or "—"
    _log(db, doc, ACTOR_AI, "Süni intellekt təhlili", None,
         f"{code}, əminlik {round((res.get('confidence') or 0) * 100)}%")
    _log(db, doc, ACTOR_AI, "Status dəyişdi", STATUS_RECEIVED, doc.status)
    db.commit()
    db.refresh(doc)
    return document_out(doc)


@router.get("")
def list_documents(status: Optional[str] = None, department_id: Optional[int] = None,
                   overdue: Optional[bool] = None, db: Session = Depends(get_db)):
    q = select(Document).order_by(Document.uploaded_at.desc(), Document.id.desc())
    if status:
        q = q.where(Document.status == status)
    if department_id:
        q = q.where(Document.department_id == department_id)
    docs = list(db.scalars(q))
    if overdue:
        docs = [d for d in docs if is_overdue(d)]
    return [document_out(d) for d in docs]


@router.get("/{doc_id}")
def get_document(doc_id: int, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    out = document_out(doc)
    out["history"] = [history_out(h) for h in doc.history]
    out["text_preview"] = None
    if doc.mime == DOCX_MIME:
        try:
            out["text_preview"] = docx_to_text(ROOT / doc.file_path)
        except Exception:
            out["text_preview"] = None
    return out


@router.get("/{doc_id}/file")
def get_file(doc_id: int, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    path = ROOT / doc.file_path
    if not path.exists():
        raise HTTPException(404, "Fayl tapılmadı")
    return FileResponse(path, media_type=doc.mime, filename=doc.original_name, content_disposition_type="inline")


@router.post("/{doc_id}/review")
def review(doc_id: int, body: ReviewIn, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    new_dept = db.get(Department, body.department_id)
    if not new_dept:
        raise HTTPException(400, "Şöbə tapılmadı")
    old_dept = doc.department
    if doc.ai_department_id != new_dept.id:
        db.add(Correction(document_id=doc.id, ai_department_id=doc.ai_department_id,
                          correct_department_id=new_dept.id, comment=body.comment))
    if doc.department_id != new_dept.id:
        _log(db, doc, ACTOR_OPERATOR, "Şöbə dəyişdi", old_dept.name_az if old_dept else None, new_dept.name_az)
    else:
        _log(db, doc, ACTOR_OPERATOR, "Şöbə təsdiq edildi", None, new_dept.name_az)
    if body.comment:
        _log(db, doc, ACTOR_OPERATOR, "Şərh", None, body.comment)
    doc.department_id = new_dept.id
    if doc.status != STATUS_ROUTED:
        _log(db, doc, ACTOR_OPERATOR, "Status dəyişdi", doc.status, STATUS_ROUTED)
        doc.status = STATUS_ROUTED
    db.commit()
    db.refresh(doc)
    return document_out(doc)


@router.post("/{doc_id}/status")
def set_status(doc_id: int, body: StatusIn, db: Session = Depends(get_db)):
    if body.status not in STATUSES:
        raise HTTPException(400, f"Yanlış status: {body.status}")
    doc = _get(db, doc_id)
    if doc.status != body.status:
        _log(db, doc, ACTOR_OPERATOR, "Status dəyişdi", doc.status, body.status)
        doc.status = body.status
        db.commit()
        db.refresh(doc)
    return document_out(doc)
