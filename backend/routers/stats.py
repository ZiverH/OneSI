from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.schema import STATUS_REJECTED, STATUS_REVIEW, STATUSES
from backend.db import get_db
from backend.models import Department, Document, DocumentDepartment
from backend.serializers import is_overdue

router = APIRouter()


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    all_docs = list(db.scalars(select(Document)))
    docs = [d for d in all_docs if d.status != STATUS_REJECTED]  # junk does not count in the dashboard
    depts = list(db.scalars(select(Department).order_by(Department.id)))
    total = len(docs)
    by_status = {s: 0 for s in STATUSES}
    for d in all_docs:
        by_status[d.status] = by_status.get(d.status, 0) + 1
    counts: dict[int, int] = {}
    for d in docs:
        if d.department_id:
            counts[d.department_id] = counts.get(d.department_id, 0) + 1
    active = {d.id for d in docs}
    co_counts: dict[int, int] = {}
    for link in db.scalars(select(DocumentDepartment)):
        if link.document_id not in active:
            continue
        co_counts[link.department_id] = co_counts.get(link.department_id, 0) + 1
    multi = len({link.document_id for link in db.scalars(select(DocumentDepartment)) if link.document_id in active})
    confs = [d.confidence for d in docs if d.confidence is not None]
    costs = [d.cost_usd for d in all_docs if d.cost_usd is not None]  # junk that reached the AI also cost money
    return {
        "total": total,
        "overdue": sum(1 for d in docs if is_overdue(d)),
        "avg_confidence": round(sum(confs) / len(confs), 3) if confs else None,
        "review_share": round(by_status.get(STATUS_REVIEW, 0) / total, 3) if total else 0,
        "by_status": by_status,
        "rejected": by_status.get(STATUS_REJECTED, 0),
        "multi_department": multi,
        "cost_total": round(sum(costs), 4) if costs else None,
        "cost_per_doc": round(sum(costs) / len(costs), 5) if costs else None,
        "cost_docs": len(costs),
        "by_department": [
            {"id": dp.id, "code": dp.code, "name_az": dp.name_az, "count": counts.get(dp.id, 0),
             "co_count": co_counts.get(dp.id, 0)} for dp in depts
        ],
    }
