import json
from datetime import date

from backend.models import Department, Document, History
from ai.schema import STATUS_CLOSED, STATUS_REJECTED


def is_overdue(doc: Document) -> bool:
    return bool(doc.deadline and doc.deadline < date.today() and doc.status not in (STATUS_CLOSED, STATUS_REJECTED))


def dept_short(d: Department | None) -> dict | None:
    return {"id": d.id, "code": d.code, "name_az": d.name_az} if d else None


def dept_full(d: Department) -> dict:
    return {
        "id": d.id, "code": d.code, "name_az": d.name_az, "description_az": d.description_az,
        "responsible_name": d.responsible_name, "responsible_contact": d.responsible_contact,
    }


def _iso(v):
    return v.isoformat() if v else None


def document_out(doc: Document) -> dict:
    return {
        "id": doc.id,
        "original_name": doc.original_name,
        "uploaded_at": _iso(doc.uploaded_at),
        "mime": doc.mime,
        "file_url": f"/documents/{doc.id}/file",
        "doc_type": doc.doc_type,
        "sender": doc.sender,
        "doc_number": doc.doc_number,
        "doc_date": _iso(doc.doc_date),
        "subject": doc.subject,
        "deadline": _iso(doc.deadline),
        "amount": doc.amount,
        "summary_az": doc.summary_az,
        "department_id": doc.department_id,
        "department": dept_short(doc.department),
        "ai_department_id": doc.ai_department_id,
        "ai_department": dept_short(doc.ai_department),
        "ai_reason_az": doc.ai_reason_az,
        "confidence": doc.confidence,
        "status": doc.status,
        "model_used": doc.model_used,
        "latency_ms": doc.latency_ms,
        "input_tokens": doc.input_tokens,
        "output_tokens": doc.output_tokens,
        "cost_usd": doc.cost_usd,
        "error": doc.error,
        "overdue": is_overdue(doc),
        "scoring": _json(doc.scoring_json),
        "source": doc.source or "Yükləmə",
        "co_departments": [
            {**dept_short(l.department), "role": l.role, "source": l.source, "reason_az": l.reason_az}
            for l in doc.co_links if l.department
        ],
        "source_from": doc.source_from,
    }


def _json(v):
    try:
        return json.loads(v) if v else None
    except ValueError:
        return None


def history_out(h: History) -> dict:
    return {"id": h.id, "at": _iso(h.at), "actor": h.actor, "action": h.action,
            "old_value": h.old_value, "new_value": h.new_value}
