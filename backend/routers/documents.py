import hashlib
import json
import logging
import mimetypes
import os
import re
import shutil
import tempfile
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ai.classifier import classify_document, fast_model
from ai.files import SUPPORTED, sniff_pdf
from ai.providers import claude as claude_provider
from ai.rules import document_text, norm
from ai.schema import (STATUS_CLOSED, STATUS_IN_PROGRESS, STATUS_RECEIVED, STATUS_REJECTED, STATUS_REVIEW,
                       STATUS_ROUTED, STATUSES)
from backend.archives import ARCHIVE_EXTS, MAX_FILES, ArchiveError, unpack
from backend.db import ROOT, SessionLocal, get_db
from ai.coexec import ROLES, SOURCE_OPERATOR
from backend.models import Correction, Department, Document, DocumentDepartment, History
from backend.serializers import dept_full, document_out, history_out, is_overdue

log = logging.getLogger("onesi")
router = APIRouter(prefix="/documents")

UPLOAD_DIR = ROOT / (os.getenv("UPLOAD_DIR") or "uploads")
STAGING_DIR = UPLOAD_DIR / "staging"
ACTOR_AI = "Süni intellekt"
ACTOR_OPERATOR = "Operator"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_UPLOAD_BYTES = 200 * 1024 * 1024
# rough USD per document, for the confirmation dialog only
COST_PER_DOC = {"claude-opus": 0.03, "claude-sonnet": 0.015, "claude-haiku": 0.0011, "claude-fable": 0.06}

_executor = ThreadPoolExecutor(max_workers=int(os.getenv("AI_WORKERS") or 3), thread_name_prefix="ai")
_inflight: set[int] = set()  # queued or running, so a document is never analyzed (and billed) twice
_inflight_lock = threading.Lock()


def _queue(doc_id: int) -> bool:
    with _inflight_lock:
        if doc_id in _inflight:
            return False
        _inflight.add(doc_id)
    _executor.submit(_analyze_background, doc_id)
    return True


class CoDeptIn(BaseModel):
    department_id: int
    role: str = "icra üçün"


class ReviewIn(BaseModel):
    department_id: int
    comment: Optional[str] = None
    co_departments: Optional[list[CoDeptIn]] = None  # None = keep as is; [] = remove all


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


def _local_file(doc: Document) -> Path:
    """Path of the stored file; restored from the DB copy when the disk lost it (fresh deploy)."""
    path = ROOT / doc.file_path
    if not path.exists() and doc.file_data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(doc.file_data)
    return path


def _create_document(db: Session, name: str, data: bytes, actor: str = ACTOR_OPERATOR,
                     action: str = "Sənəd yükləndi", **source) -> Document:
    ext = Path(name).suffix.lower()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    stored.write_bytes(data)
    if sniff_pdf(stored):
        mime = "application/pdf"
    elif ext == ".docx":
        mime = DOCX_MIME
    elif ext == ".txt":
        mime = "text/plain; charset=utf-8"
    else:
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    try:
        file_path = str(stored.relative_to(ROOT))
    except ValueError:  # UPLOAD_DIR outside the project (absolute path); ROOT / abs_path == abs_path
        file_path = str(stored)
    doc = Document(file_path=file_path, original_name=name, mime=mime, status=STATUS_RECEIVED,
                   file_sha256=hashlib.sha256(data).hexdigest(), file_data=data, **source)
    db.add(doc)
    db.flush()
    _log(db, doc, actor, action, None, STATUS_RECEIVED)
    db.commit()
    return doc


def _departments(db: Session) -> list[dict]:
    return [dept_full(d) for d in db.scalars(select(Department).order_by(Department.id))]


def _stems(text: str) -> set[str]:
    # crude stemming for an agglutinative language: compare the first 6 letters of words
    return {w[:6] for w in re.findall(r"\w+", norm(text)) if len(w) >= 4}


MIN_SIMILARITY = 0.08  # below this a past correction is noise for the model, not a lesson


def _examples(db: Session, path: str, exclude_id: int, limit: int = 3) -> list[dict]:
    """Operator corrections most similar to this document, as few-shot examples for the prompt."""
    rows = db.execute(
        select(Correction, Document).join(Document, Correction.document_id == Document.id)
        .where(Document.id != exclude_id).order_by(Correction.at.desc(), Correction.id.desc()).limit(200)
    ).all()
    if not rows:
        return []
    codes = {d.id: d.code for d in db.scalars(select(Department))}
    words = _stems(document_text(path)[:4000])
    seen, scored = set(), []
    for i, (corr, d) in enumerate(rows):
        desc = " — ".join(x for x in (d.subject, d.summary_az) if x)
        if d.id in seen or not desc or corr.correct_department_id not in codes:
            continue
        seen.add(d.id)
        t = _stems(desc)
        sim = len(words & t) / len(words | t) if words and t else 0.0
        if sim < MIN_SIMILARITY:
            continue
        scored.append((sim, -i, {"text": desc[:300], "correct": codes[corr.correct_department_id],
                                  "ai": codes.get(corr.ai_department_id), "doc_id": d.id, "sim": round(sim, 2)}))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [x[2] for x in scored[:limit]]


COPY_FIELDS = ("doc_type", "sender", "doc_number", "doc_date", "subject", "deadline", "amount", "summary_az",
               "ai_department_id", "ai_reason_az", "confidence", "scoring_json", "raw_ai_json")
FINAL_STATUSES = (STATUS_ROUTED, STATUS_IN_PROGRESS, STATUS_CLOSED)


def _original_of(db: Session, doc: Document) -> Document | None:
    """An earlier, already analyzed document with exactly the same file content."""
    if not doc.file_sha256:
        return None
    return db.scalars(select(Document).where(
        Document.file_sha256 == doc.file_sha256, Document.id != doc.id,
        Document.status != STATUS_RECEIVED, Document.model_used.is_not(None), Document.error.is_(None),
    ).order_by(Document.id)).first()


def _copy_duplicate(db: Session, doc: Document, orig: Document):
    """Same file again (re-sent letter, forwarded attachment): reuse the analysis, no AI call, no cost."""
    for f in COPY_FIELDS:
        setattr(doc, f, getattr(orig, f))
    doc.department_id = orig.department_id
    doc.model_used = f"dublikat №{orig.id}"
    doc.latency_ms, doc.input_tokens, doc.output_tokens, doc.cost_usd = 0, 0, 0, 0.0
    doc.error = None
    doc.status = STATUS_ROUTED if orig.status in FINAL_STATUSES else orig.status
    doc.co_links = [DocumentDepartment(department_id=l.department_id, role=l.role, source=l.source, reason_az=l.reason_az)
                    for l in orig.co_links]
    _log(db, doc, ACTOR_AI, "Dublikat aşkarlandı", None,
         f"№{orig.id} ({orig.original_name}) ilə eyni fayl — təhlil təkrarlanmadı, xərc 0")
    _log(db, doc, ACTOR_AI, "Status dəyişdi", STATUS_RECEIVED, doc.status)
    db.commit()


def _analyze_and_save(db: Session, doc: Document):
    orig = _original_of(db, doc) if doc.model_used is None else None  # re-analysis asked for a fresh look
    if orig:
        _copy_duplicate(db, doc, orig)
        return
    departments = _departments(db)
    path = str(_local_file(doc))
    examples = _examples(db, path, doc.id)
    db.commit()  # release the sqlite lock while the model works
    res = classify_document(path, departments, examples=[{k: x[k] for k in ("text", "correct", "ai")} for x in examples])
    db.refresh(doc)
    _apply_result(db, doc, res, {d["code"]: d["id"] for d in departments})
    if examples and doc.model_used and not doc.error:
        _log(db, doc, ACTOR_AI, "Əvvəlki düzəlişlərdən öyrəndi", None,
             "; ".join(f"№{x['doc_id']} → {x['correct']} (oxşarlıq {int(x['sim'] * 100)}%)" for x in examples))
        db.commit()


def _analyze_background(doc_id: int):
    try:
        with SessionLocal() as db:
            doc = db.get(Document, doc_id)
            if doc:
                _analyze_and_save(db, doc)
    except Exception as e:  # never leave a document stuck silently
        log.exception("background analysis failed for document %s", doc_id)
        with SessionLocal() as db:
            doc = db.get(Document, doc_id)
            if doc and doc.status == STATUS_RECEIVED:
                doc.error = f"Daxili xəta: {type(e).__name__}"
                _log(db, doc, ACTOR_AI, "Status dəyişdi", doc.status, STATUS_REVIEW)
                doc.status = STATUS_REVIEW
                db.commit()
    finally:
        with _inflight_lock:
            _inflight.discard(doc_id)


@router.post("/upload")
def upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    name = Path(file.filename or "sened").name
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED:
        raise HTTPException(400, f"Dəstəklənməyən fayl növü: {ext or '?'} (PDF, JPG, PNG, DOCX, TXT)")
    doc = _create_document(db, name, file.file.read())
    _analyze_and_save(db, doc)
    db.refresh(doc)
    return document_out(doc)


def _est_cost(n: int) -> tuple[str, float]:
    from ai import mode
    from ai.providers import local
    if mode.get() == "local":
        return f"{local.model_name()} (lokal)", 0.0
    model = claude_provider.model_name() if mode.get() == "claude" else os.getenv("GEMINI_MODEL") or "gemini"
    per = next((v for k, v in COST_PER_DOC.items() if model.startswith(k)), 0.015)
    fast = fast_model(mode.get())
    if fast:  # every document on the fast model, ~15% re-read by the main one
        fast_per = next((v for k, v in COST_PER_DOC.items() if fast.startswith(k)), 0.0011)
        return f"{fast} → {model}", round(n * (fast_per + 0.15 * per), 2)
    return model, round(n * per, 2)


def _batch_dir(batch_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", batch_id):
        raise HTTPException(404, "Paket tapılmadı")
    d = STAGING_DIR / batch_id
    if not (d / "manifest.json").exists():
        raise HTTPException(404, "Paket tapılmadı və ya artıq başladılıb")
    return d


@router.post("/batch/prepare")
def batch_prepare(files: list[UploadFile] = File(...)):
    """Unpacks archives and stages documents; nothing is sent to the AI until /start."""
    found: list[tuple[str, bytes]] = []
    skipped: list[dict] = []
    for f in files:
        name = Path(f.filename or "sened").name
        ext = Path(name).suffix.lower()
        if f.size is not None and f.size > MAX_UPLOAD_BYTES:
            skipped.append({"name": name, "reason": "fayl çox böyükdür"})
            continue
        if ext in ARCHIVE_EXTS:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                shutil.copyfileobj(f.file, tmp)
            try:
                members, skip = unpack(tmp.name, ext)
            except ArchiveError as e:
                skipped.append({"name": name, "reason": str(e)})
                continue
            finally:
                os.unlink(tmp.name)
            found += [(f"{name}: {m.name}", m.data) for m in members]
            skipped += [{"name": f"{name}: {s.name}", "reason": s.reason} for s in skip]
        elif ext in SUPPORTED:
            found.append((name, f.file.read()))
        else:
            skipped.append({"name": name, "reason": "dəstəklənməyən fayl növü"})

    for name, _ in found[MAX_FILES:]:
        skipped.append({"name": name, "reason": f"limit: bir dəfəyə {MAX_FILES} sənəd"})
    found = found[:MAX_FILES]

    batch_id = None
    if found:
        batch_id = uuid.uuid4().hex
        d = STAGING_DIR / batch_id
        d.mkdir(parents=True)
        manifest = []
        for i, (name, data) in enumerate(found):
            fname = f"{i}{Path(name).suffix.lower()}"
            (d / fname).write_bytes(data)
            manifest.append({"name": name, "file": fname})
        (d / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    model, cost = _est_cost(len(found))
    return {"batch_id": batch_id, "files": [n for n, _ in found], "skipped": skipped,
            "count": len(found), "model": model, "est_cost_usd": cost}


@router.post("/batch/{batch_id}/start")
def batch_start(batch_id: str, db: Session = Depends(get_db)):
    d = _batch_dir(batch_id)
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    (d / "manifest.json").unlink()  # a second /start must not double-charge
    docs = [_create_document(db, m["name"], (d / m["file"]).read_bytes()) for m in manifest]
    shutil.rmtree(d, ignore_errors=True)
    for doc in docs:
        _queue(doc.id)
    return [document_out(doc) for doc in docs]


@router.delete("/batch/{batch_id}")
def batch_cancel(batch_id: str):
    shutil.rmtree(_batch_dir(batch_id), ignore_errors=True)
    return {"ok": True}


def _co_text(doc: Document) -> str:
    return ", ".join(f"{l.department.name_az} ({l.role})" for l in doc.co_links if l.department) or "yoxdur"


def _set_co_departments(db: Session, doc: Document, items: list[tuple], keep_operator: bool, actor: str = ACTOR_AI):
    """items: (department_id, role, source, reason). Replaces the links; logs the change to history."""
    before = _co_text(doc)
    kept = [l for l in doc.co_links if keep_operator and l.source == SOURCE_OPERATOR]
    taken = {l.department_id for l in kept} | {doc.department_id}
    doc.co_links = kept
    for dept_id, role, source, reason in items:
        if dept_id in taken:
            continue
        taken.add(dept_id)
        doc.co_links.append(DocumentDepartment(department_id=dept_id, role=role if role in ROLES else ROLES[1],
                                               source=source, reason_az=reason))
    db.flush()
    for l in doc.co_links:
        db.refresh(l, ["department"])
    after = _co_text(doc)
    if after != before:
        _log(db, doc, actor, "Həmicraçılar", before if before != "yoxdur" else None, after)


def _apply_result(db: Session, doc: Document, res: dict, by_code: dict):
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
    doc.input_tokens = res.get("input_tokens")
    doc.output_tokens = res.get("output_tokens")
    doc.cost_usd = res.get("cost_usd")
    doc.error = res.get("error")
    doc.raw_ai_json = res.get("raw_ai_json")
    doc.scoring_json = json.dumps(res["scoring"], ensure_ascii=False) if res.get("scoring") else None
    doc.status = res["status"]
    _set_co_departments(db, doc, [
        (by_code[c["code"]], c["role"], c["source"], c.get("reason_az"))
        for c in res.get("co_departments") or [] if c.get("code") in by_code and by_code[c["code"]] != dept_id
    ], keep_operator=True)

    fp = res.get("first_pass")
    if fp:
        _log(db, doc, ACTOR_AI, "Birinci mərhələ (sürətli model)", None,
             f"{fp.get('model')}: {fp.get('department_code') or '—'}, əminlik {round((fp.get('confidence') or 0) * 100)}% — "
             f"şübhəli olduğu üçün güclü modelə göndərildi ({'; '.join(fp.get('review_reasons') or []) or 'xəta'})")
    code = res.get("department_code") or "—"
    _log(db, doc, ACTOR_AI, "Süni intellekt təhlili", None,
         f"{code}, əminlik {round((res.get('confidence') or 0) * 100)}%")
    reasons = (res.get("scoring") or {}).get("review_reasons") or []
    if doc.status == STATUS_REJECTED and reasons:
        _log(db, doc, ACTOR_AI, "Rədd edilmə səbəbi", None, "; ".join(reasons))
    if doc.status == STATUS_REVIEW and reasons:
        _log(db, doc, ACTOR_AI, "Yoxlamaya göndərilmə səbəbi", None, "; ".join(reasons))
    _log(db, doc, ACTOR_AI, "Status dəyişdi", STATUS_RECEIVED, doc.status)
    db.commit()


@router.get("")
def list_documents(status: Optional[str] = None, department_id: Optional[int] = None,
                   overdue: Optional[bool] = None, ids: Optional[str] = None, db: Session = Depends(get_db)):
    q = select(Document).order_by(Document.uploaded_at.desc(), Document.id.desc())
    if ids:
        id_list = [int(x) for x in ids.split(",") if x.strip().isdigit()][:200]
        q = q.where(Document.id.in_(id_list))
    if status:
        q = q.where(Document.status == status)
    if department_id:  # the department's own documents: main executor or co-executor
        q = q.where(or_(Document.department_id == department_id, Document.id.in_(
            select(DocumentDepartment.document_id).where(DocumentDepartment.department_id == department_id))))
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
    if doc.mime == DOCX_MIME or (doc.mime or "").startswith("text/plain"):
        try:
            out["text_preview"] = document_text(str(_local_file(doc)))
        except Exception:
            out["text_preview"] = None
    return out


@router.get("/{doc_id}/file")
def get_file(doc_id: int, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    path = _local_file(doc)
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
    if body.co_departments is not None:
        _set_co_departments(db, doc, [(c.department_id, c.role, SOURCE_OPERATOR, None) for c in body.co_departments
                                      if db.get(Department, c.department_id)], keep_operator=False, actor=ACTOR_OPERATOR)
    else:
        stale = [l for l in doc.co_links if l.department_id == new_dept.id]  # new main can't also be a co-executor
        for l in stale:
            doc.co_links.remove(l)
    if doc.status != STATUS_ROUTED:
        _log(db, doc, ACTOR_OPERATOR, "Status dəyişdi", doc.status, STATUS_ROUTED)
        doc.status = STATUS_ROUTED
    db.commit()
    db.refresh(doc)
    return document_out(doc)


@router.post("/{doc_id}/analyze")
def analyze(doc_id: int, db: Session = Depends(get_db)):
    """Re-run the AI for a document stuck in 'Daxil oldu' (e.g. the server restarted mid-batch)."""
    doc = _get(db, doc_id)
    if doc.status != STATUS_RECEIVED:
        raise HTTPException(400, "Yalnız 'Daxil oldu' statusunda olan sənəd yenidən təhlil edilə bilər")
    if not _queue(doc.id):
        raise HTTPException(409, "Sənəd artıq təhlil olunur")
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
