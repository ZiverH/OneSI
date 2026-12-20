"""Employee profiles, personal inbox and person-to-person forwarding with an AI suggestion.

The suggestion is free: it reuses the stored AI analysis (department, confidence, co-executors), no new model call.
The current user is sent in the X-User-Id header (demo login by picking a profile)."""
import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai.schema import STATUS_CLOSED, STATUS_IN_PROGRESS, STATUS_REJECTED, STATUS_ROUTED
from backend.db import get_db
from backend.models import Assignment, Correction, Department, Document, History, User
from backend.serializers import dept_short, document_out

router = APIRouter(tags=["people"])

P_APPROVE = "Dərkənar layihəsinin təsdiqi üçün"
P_EXEC = "İcra üçün"
P_INFO = "Məlumat üçün"
PURPOSES = (P_APPROVE, P_EXEC, P_INFO)
ROLE_AZ = {"rector": "Rektor", "registrar": "Qeydiyyat", "head": "Rəhbər", "employee": "Əməkdaş"}


def user_out(u: User | None) -> dict | None:
    if not u:
        return None
    return {"id": u.id, "full_name": u.full_name, "unit_name": u.unit_name, "role": u.role,
            "role_az": ROLE_AZ.get(u.role, u.role), "department": dept_short(u.department)}


def assignment_out(a: Assignment) -> dict:
    return {"id": a.id, "document_id": a.document_id, "purpose": a.purpose, "comment": a.comment,
            "from_user": user_out(a.from_user), "to_user": user_out(a.to_user), "followed_ai": a.followed_ai,
            "at": a.at.isoformat() if a.at else None, "done_at": a.done_at.isoformat() if a.done_at else None}


def current_user(x_user_id: Optional[str] = Header(None), db: Session = Depends(get_db)) -> User:
    u = db.get(User, int(x_user_id)) if x_user_id and x_user_id.isdigit() else None
    if not u:
        raise HTTPException(401, "Profil seçilməyib")
    return u


@router.get("/users")
def users(q: str = "", department_id: Optional[int] = None, limit: int = 30, db: Session = Depends(get_db)):
    stmt = select(User)
    if department_id:
        stmt = stmt.where(User.department_id == department_id)
    found = list(db.scalars(stmt))
    if q.strip():  # in Python: sqlite lower() does not fold Ə, Ü, İ
        needle = q.strip().casefold()
        found = [u for u in found if needle in f"{u.full_name} {u.unit_name or ''}".casefold()]
    role_rank = {"rector": 0, "registrar": 1, "head": 2}
    found.sort(key=lambda u: (role_rank.get(u.role, 3), u.full_name))
    return [user_out(u) for u in found[:limit]]


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


def _head(db: Session, dept_id: int | None) -> User | None:
    if not dept_id:
        return None
    people = list(db.scalars(select(User).where(User.department_id == dept_id)))
    for role in ("rector", "head", "registrar", "employee"):
        for u in people:
            if u.role == role:
                return u
    return None


def _rector(db: Session) -> User | None:
    return db.scalar(select(User).where(User.role == "rector").limit(1))


def _alt(doc: Document, db: Session) -> dict | None:
    try:
        raw = json.loads(doc.raw_ai_json or "{}")
    except ValueError:
        return None
    code, conf = raw.get("department_code_alt"), raw.get("confidence_alt")
    d = db.scalar(select(Department).where(Department.code == code)) if code else None
    return {"department": dept_short(d), "confidence": conf} if d and conf else None


def _acceptance(db: Session) -> dict:
    decided = list(db.scalars(select(Assignment.followed_ai).where(Assignment.followed_ai.is_not(None))))
    return {"decided": len(decided), "followed": sum(1 for x in decided if x),
            "rate": round(sum(1 for x in decided if x) / len(decided), 3) if decided else None}


def suggestion(db: Session, doc: Document, me: User) -> dict:
    """Who the current user should send the document to, built from the stored AI analysis."""
    dept = doc.department or doc.ai_department
    out = {"department": dept_short(dept), "confidence": doc.confidence, "reason_az": doc.ai_reason_az,
           "alternative": _alt(doc, db), "acceptance": _acceptance(db), "recipients": [], "message": "",
           "employees": []}
    if doc.status == STATUS_REJECTED:
        out["message"] = "Sənəd rədd edilib — göndərilməsi lazım deyil."
        return out
    head = _head(db, dept.id if dept else None)
    co = [(_head(db, l.department_id), l.role) for l in doc.co_links]
    co = [(u, role) for u, role in co if u and (not head or u.id != head.id)]

    if me.role == "registrar":
        rector = _rector(db)
        if rector:
            out["recipients"].append({"user": user_out(rector), "purpose": P_APPROVE,
                                      "why": "Dərkənar layihəsi rektorun təsdiqinə göndərilir"})
        draft = [f"{P_EXEC} — {head.full_name} ({dept.name_az})"] if head and dept else []
        draft += [f"{role} — {u.full_name} ({u.department.name_az if u.department else ''})" for u, role in co]
        out["draft"] = draft
        out["message"] = "Sİ dərkənar layihəsini hazırlayıb: təsdiq üçün rektora göndərin."
    elif dept and me.department_id == dept.id and me.role in ("head", "employee") and me.role != "rector":
        if me.role == "head":
            out["employees"] = [user_out(u) for u in db.scalars(
                select(User).where(User.department_id == dept.id, User.id != me.id).order_by(User.full_name))]
            out["message"] = f"Sənəd sizin bölməyə aiddir ({dept.name_az}). İcraçı əməkdaşı seçin."
        else:
            out["message"] = "Sənəd sizin bölməyə aiddir. İcra etdikdən sonra «İcra edildi» düyməsini basın."
    else:
        if head:
            out["recipients"].append({"user": user_out(head), "purpose": P_EXEC,
                                      "why": f"Sİ sənədi «{dept.name_az}» bölməsinə aid edir"})
        for u, role in co:
            out["recipients"].append({"user": user_out(u), "purpose": role if role in PURPOSES else P_INFO,
                                      "why": "Həmicraçı bölmə"})
        if me.role != "rector" and dept and me.department_id != dept.id:
            out["message"] = f"Sİ hesab edir ki, sənəd sizin bölməyə yox, «{dept.name_az}» bölməsinə aiddir."
        elif dept:
            out["message"] = f"Sİ təklifi: icra üçün «{dept.name_az}»."
    return out


@router.get("/inbox")
def inbox(user: User = Depends(current_user), db: Session = Depends(get_db)):
    mine = list(db.scalars(select(Assignment).where(Assignment.to_user_id == user.id, Assignment.done_at.is_(None))
                           .order_by(Assignment.at.desc())))
    items = [{"assignment": assignment_out(a), "document": document_out(a.document)} for a in mine]
    new = []
    if user.role == "registrar":
        routed = select(Assignment.document_id)
        docs = db.scalars(select(Document).where(Document.id.not_in(routed), Document.status != STATUS_REJECTED,
                                                 Document.model_used.is_not(None))
                          .order_by(Document.uploaded_at.desc()).limit(50))
        new = [document_out(d) for d in docs]
    sent = db.scalars(select(Assignment).where(Assignment.from_user_id == user.id)
                      .order_by(Assignment.at.desc()).limit(20))
    return {"user": user_out(user), "items": items, "new": new, "sent": [assignment_out(a) for a in sent]}


def can_forward(db: Session, doc: Document, user: User) -> tuple[bool, str]:
    """A person forwards only while the document is on their desk: an open assignment to them,
    or (registry / rector) a document nobody has sent yet."""
    if doc.status in (STATUS_REJECTED, STATUS_CLOSED):
        return False, "Sənəd bağlanıb və ya rədd edilib."
    mine = db.scalar(select(Assignment.id).where(Assignment.document_id == doc.id, Assignment.to_user_id == user.id,
                                                 Assignment.done_at.is_(None)).limit(1))
    if mine:
        return True, ""
    started = db.scalar(select(Assignment.id).where(Assignment.document_id == doc.id).limit(1))
    if not started and user.role in ("registrar", "rector"):
        return True, ""
    sent = db.scalar(select(Assignment.id).where(Assignment.document_id == doc.id,
                                                 Assignment.from_user_id == user.id).limit(1))
    if sent:
        return False, "Siz bu sənədi artıq göndərmisiniz."
    return False, "Sənəd sizə göndərilməyib."


@router.get("/documents/{doc_id}/route")
def route(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Sənəd tapılmadı")
    chain = db.scalars(select(Assignment).where(Assignment.document_id == doc_id).order_by(Assignment.at))
    open_mine = db.scalar(select(Assignment).where(Assignment.document_id == doc_id, Assignment.to_user_id == user.id,
                                                   Assignment.done_at.is_(None)))
    ok, why = can_forward(db, doc, user)
    return {"chain": [assignment_out(a) for a in chain], "suggestion": suggestion(db, doc, user),
            "my_assignment": assignment_out(open_mine) if open_mine else None, "me": user_out(user),
            "can_forward": ok, "cannot_reason": why}


class ForwardItem(BaseModel):
    user_id: int
    purpose: str = P_EXEC


class ForwardIn(BaseModel):
    to_user_ids: list[int] = []
    purpose: str = P_EXEC
    items: list[ForwardItem] = []  # per-recipient purpose (main executor + co-executors in one step)
    comment: Optional[str] = None


@router.post("/documents/{doc_id}/forward")
def forward(doc_id: int, body: ForwardIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Sənəd tapılmadı")
    items = body.items or [ForwardItem(user_id=i, purpose=body.purpose) for i in body.to_user_ids]
    if any(it.purpose not in PURPOSES for it in items):
        raise HTTPException(400, "Məqsəd düzgün deyil")
    ok, why = can_forward(db, doc, user)
    if not ok:
        raise HTTPException(409, why)
    pairs, seen = [], set()
    for it in items:
        t = db.get(User, it.user_id)
        if t and t.id != user.id and t.id not in seen:
            seen.add(t.id)
            pairs.append((t, it.purpose))
    if not pairs:
        raise HTTPException(400, "Alıcı seçilməyib")
    targets = [t for t, _ in pairs]
    sug = suggestion(db, doc, user)
    ai_depts = {r["user"]["department"]["id"] for r in sug["recipients"] if r["user"].get("department")}
    ai_users = {r["user"]["id"] for r in sug["recipients"]}
    now = datetime.now()
    for a in db.scalars(select(Assignment).where(Assignment.document_id == doc_id, Assignment.to_user_id == user.id,
                                                 Assignment.done_at.is_(None))):
        a.done_at = now
    for t, purpose in pairs:
        followed = None
        if ai_users:  # a colleague from the same unit still counts as following the AI
            followed = t.id in ai_users or (t.department_id in ai_depts)
        db.add(Assignment(document_id=doc_id, from_user_id=user.id, to_user_id=t.id, purpose=purpose,
                          comment=body.comment, followed_ai=followed, at=now))
        db.add(History(document_id=doc_id, actor=user.full_name, action=f"Göndərildi: {purpose}", old_value=None,
                       new_value=t.full_name + (f" — {body.comment}" if body.comment else "")))
    main_purpose = pairs[0][1]

    main = targets[0]
    if main_purpose == P_EXEC and main.department_id and main.department_id != doc.department_id \
            and (user.role == "rector" or (user.role == "head" and main.department_id != user.department_id)):
        old = doc.department
        doc.department_id = main.department_id
        db.add(History(document_id=doc_id, actor=user.full_name, action="Şöbə dəyişdirildi",
                       old_value=old.name_az if old else None, new_value=main.department.name_az))
        if doc.ai_department_id != main.department_id:
            db.add(Correction(document_id=doc_id, ai_department_id=doc.ai_department_id,
                              correct_department_id=main.department_id, comment=f"{user.full_name}: göndərmə zamanı"))
    if main_purpose == P_EXEC:
        new_status = STATUS_IN_PROGRESS if user.role in ("head", "employee") else STATUS_ROUTED
        if doc.status not in (new_status, STATUS_CLOSED):
            db.add(History(document_id=doc_id, actor=user.full_name, action="Status dəyişdi",
                           old_value=doc.status, new_value=new_status))
            doc.status = new_status
    db.commit()
    return {"ok": True, "sent_to": [user_out(t) for t in targets]}


@router.post("/assignments/{assignment_id}/done")
def done(assignment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.get(Assignment, assignment_id)
    if not a or a.to_user_id != user.id:
        raise HTTPException(404, "Tapşırıq tapılmadı")
    a.done_at = datetime.now()
    db.add(History(document_id=a.document_id, actor=user.full_name, action="İcra edildi", old_value=None,
                   new_value=a.purpose))
    db.flush()
    left = db.scalar(select(func.count()).select_from(Assignment).where(Assignment.document_id == a.document_id,
                                                                         Assignment.done_at.is_(None),
                                                                         Assignment.purpose == P_EXEC))
    doc = a.document
    if not left and doc.status != STATUS_CLOSED:
        db.add(History(document_id=doc.id, actor=user.full_name, action="Status dəyişdi", old_value=doc.status,
                       new_value=STATUS_CLOSED))
        doc.status = STATUS_CLOSED
    db.commit()
    return {"ok": True, "status": doc.status}
