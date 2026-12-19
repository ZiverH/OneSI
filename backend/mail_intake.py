"""Email intake: poll an IMAP mailbox, turn each new letter into documents and send them to the AI.

The letter body becomes a .txt document (as in the BDU archive, where most citizen appeals are emails);
every supported attachment (PDF, image, DOCX, ZIP/RAR contents) becomes its own document.
"""
import email
import html
import imaplib
import logging
import os
import re
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from email import policy
from email.utils import parseaddr, parsedate_to_datetime
from hashlib import sha1
from pathlib import Path

from sqlalchemy import select

from ai.files import SUPPORTED
from backend.archives import ARCHIVE_EXTS, MAX_FILES, ArchiveError, unpack
from backend.db import SessionLocal
from backend.models import Document, MailState

log = logging.getLogger("onesi.mail")

SOURCE = "E-poçt"
ACTOR = "E-poçt"
MIN_BODY_CHARS = 30       # shorter bodies ("see attached") are not documents on their own
COVER_LETTER_CHARS = 400  # with attachments, the body is a separate document only if it is this long
MAX_ATTACHMENT_BYTES = 30 * 1024 * 1024


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def config() -> dict:
    return {
        "host": _env("IMAP_HOST"),
        "port": int(_env("IMAP_PORT", "993")),
        "user": _env("IMAP_USER"),
        "password": os.getenv("IMAP_PASSWORD") or "",
        "folder": _env("IMAP_FOLDER", "INBOX"),
        "enabled": _env("MAIL_ENABLED", "false").lower() in ("1", "true", "yes"),
        "interval": max(15, int(_env("MAIL_POLL_SECONDS", "60"))),
        "max_per_poll": max(1, int(_env("MAIL_MAX_PER_POLL", "10"))),
        "auto_analyze": _env("MAIL_AUTO_ANALYZE", "true").lower() in ("1", "true", "yes"),
    }


def configured(cfg: dict | None = None) -> bool:
    cfg = cfg or config()
    return bool(cfg["host"] and cfg["user"] and cfg["password"])


@dataclass
class ParsedMail:
    message_id: str
    sender: str
    subject: str
    date: datetime | None
    body: str
    attachments: list[tuple[str, bytes]] = field(default_factory=list)


def _html_to_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"[ \t\xa0]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


def _safe_name(name: str) -> str:
    name = Path(name.replace("\\", "/")).name
    name = re.sub(r'[\x00-\x1f<>:"/|?*]+', "_", name).strip(" .")
    return name[:150] or "qoshma"


def parse(raw: bytes) -> ParsedMail:
    msg = email.message_from_bytes(raw, policy=policy.default)
    sender = str(msg.get("From") or "")
    subject = re.sub(r"\s+", " ", str(msg.get("Subject") or "")).strip()
    mid = str(msg.get("Message-ID") or "").strip() or "sha1:" + sha1(raw).hexdigest()
    try:
        date = parsedate_to_datetime(str(msg.get("Date"))) if msg.get("Date") else None
    except (TypeError, ValueError):
        date = None

    body = ""
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is not None:
        try:
            content = part.get_content()
        except (LookupError, UnicodeDecodeError):
            content = (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace")
        body = _html_to_text(content) if part.get_content_type() == "text/html" else content.strip()

    attachments = []
    for att in msg.iter_attachments():
        name = att.get_filename()
        data = att.get_payload(decode=True) or b""
        if not name:
            if att.get_content_maintype() != "image" or len(data) < 20_000:  # signatures, logos
                continue
            name = "shekil" + {"image/png": ".png", "image/jpeg": ".jpg"}.get(att.get_content_type(), ".bin")
        attachments.append((_safe_name(name), data))
    return ParsedMail(mid[:500], sender, subject, date, body, attachments)


def _letter_text(m: ParsedMail, attachment_names: list[str]) -> str:
    head = [f"Kimdən: {m.sender}", f"Mövzu: {m.subject or '—'}"]
    if m.date:
        head.append(f"Tarix: {m.date.strftime('%Y-%m-%d %H:%M')}")
    if attachment_names:
        head.append("Qoşmalar: " + ", ".join(attachment_names))
    return "\n".join(head) + "\n\n" + m.body + "\n"


def _files_from(m: ParsedMail) -> tuple[list[tuple[str, bytes]], list[dict]]:
    found, skipped = [], []
    for name, data in m.attachments:
        ext = Path(name).suffix.lower()
        if len(data) > MAX_ATTACHMENT_BYTES:
            skipped.append({"name": name, "reason": "fayl çox böyükdür"})
        elif ext in ARCHIVE_EXTS:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(data)
            try:
                members, skip = unpack(tmp.name, ext)
                found += [(f"{name}: {x.name}", x.data) for x in members]
                skipped += [{"name": f"{name}: {s.name}", "reason": s.reason} for s in skip]
            except ArchiveError as e:
                skipped.append({"name": name, "reason": str(e)})
            finally:
                os.unlink(tmp.name)
        elif ext in SUPPORTED and ext != ".txt":
            found.append((name, data))
        else:
            skipped.append({"name": name, "reason": "dəstəklənməyən fayl növü"})
    return found, skipped


def ingest(db, raw: bytes, queue=None) -> dict:
    """Store one email as documents. Returns {status, doc_ids, skipped, subject, sender}."""
    from backend.routers.documents import _create_document, _log

    m = parse(raw)
    out = {"subject": m.subject, "sender": m.sender, "doc_ids": [], "skipped": [], "status": "created"}
    if db.scalar(select(Document.id).where(Document.source_ref == m.message_id).limit(1)):
        out["status"] = "duplicate"
        return out

    files, out["skipped"] = _files_from(m)
    body_len = len(m.body.strip())
    if body_len >= (COVER_LETTER_CHARS if files else MIN_BODY_CHARS) or (not files and body_len):
        title = _safe_name(m.subject or "mövzusuz")[:80]
        files.insert(0, (f"E-poçt — {title}.txt", _letter_text(m, [n for n, _ in m.attachments]).encode("utf-8")))
    for name, _ in files[MAX_FILES:]:
        out["skipped"].append({"name": name, "reason": f"limit: bir məktubdan {MAX_FILES} sənəd"})
    files = files[:MAX_FILES]
    if not files:
        out["status"] = "empty"
        return out

    _, addr = parseaddr(m.sender)
    note = f"{m.sender} — {m.subject or 'mövzusuz'}"
    for name, data in files:
        doc = _create_document(db, name, data, actor=ACTOR, action="E-poçtdan daxil oldu",
                               source=SOURCE, source_ref=m.message_id, source_from=(addr or m.sender)[:300])
        _log(db, doc, ACTOR, "Məktub", None, note[:500])
        db.commit()
        out["doc_ids"].append(doc.id)
    if queue:
        for doc_id in out["doc_ids"]:
            queue(doc_id)
    return out


_state = {"last_poll_at": None, "last_result": None, "last_error": None, "running": False}
_poll_lock = threading.Lock()
_thread: threading.Thread | None = None


def status() -> dict:
    cfg = config()
    return {
        "configured": configured(cfg), "auto": cfg["enabled"] and configured(cfg),
        "user": cfg["user"] or None, "host": cfg["host"] or None, "folder": cfg["folder"],
        "interval_seconds": cfg["interval"], "auto_analyze": cfg["auto_analyze"],
        **{k: _state[k] for k in ("last_poll_at", "last_result", "last_error", "running")},
    }


def _get_last_uid(key: str) -> int | None:
    with SessionLocal() as db:
        st = db.get(MailState, key)
        return st.last_uid if st else None


def _set_last_uid(key: str, uid: int):
    with SessionLocal() as db:
        st = db.get(MailState, key) or MailState(key=key, last_uid=0)
        st.last_uid = max(st.last_uid or 0, uid)
        db.add(st)
        db.commit()


def _uids(imap, criteria: str) -> list[int]:
    typ, data = imap.uid("SEARCH", None, criteria)
    return sorted(int(x) for x in (data[0] or b"").split()) if typ == "OK" and data else []


def poll_once() -> dict:
    """Fetch letters newer than the last processed one (read or not), store them, mark them read.

    The first run on a mailbox takes only unread letters and remembers the newest UID; after that every
    new UID is processed even if someone already opened it in Gmail. Safe to call from the API and the poller."""
    cfg = config()
    if not configured(cfg):
        raise RuntimeError("E-poçt qoşulmayıb: .env faylında IMAP_HOST, IMAP_USER, IMAP_PASSWORD doldurun")
    if not _poll_lock.acquire(blocking=False):
        return {"busy": True, "messages": 0, "documents": 0, "letters": []}
    _state["running"] = True
    queue = None
    if cfg["auto_analyze"]:
        from backend.routers.documents import _queue as queue
    result = {"busy": False, "messages": 0, "documents": 0, "letters": [], "remaining": 0}
    started = time.perf_counter()
    try:
        imap = imaplib.IMAP4_SSL(cfg["host"], cfg["port"], timeout=30)
        try:
            imap.login(cfg["user"], cfg["password"])
            typ, _ = imap.select(cfg["folder"])
            if typ != "OK":
                raise RuntimeError(f"Qovluq tapılmadı: {cfg['folder']}")
            _, validity = imap.response("UIDVALIDITY")
            vv = (validity[0].decode() if validity and validity[0] else "0")
            key = f"{cfg['user'].lower()}|{cfg['folder']}|{vv}"
            last = _get_last_uid(key)
            if last is None:
                uids = _uids(imap, "UNSEEN")
                newest = max(_uids(imap, "ALL") or [0])
            else:
                uids = [u for u in _uids(imap, f"UID {last + 1}:*") if u > last]
                newest = 0
            result["remaining"] = max(0, len(uids) - cfg["max_per_poll"])
            batch = uids[:cfg["max_per_poll"]]
            if not result["remaining"]:
                _set_last_uid(key, newest)  # first run: older letters are history, not new documents
            for n in batch:
                uid = str(n).encode()
                typ, parts = imap.uid("FETCH", uid, "(BODY.PEEK[])")
                raw = next((p[1] for p in parts or [] if isinstance(p, tuple)), None)
                if typ != "OK" or raw is None:
                    _set_last_uid(key, n)
                    continue
                try:
                    with SessionLocal() as db:
                        r = ingest(db, raw, queue=queue)
                except Exception as e:  # a broken letter must not block the mailbox
                    log.exception("mail ingest failed uid=%s", uid)
                    r = {"status": "error", "error": str(e)[:300], "doc_ids": [], "skipped": []}
                imap.uid("STORE", uid, "+FLAGS", "(\\Seen)")
                _set_last_uid(key, n)
                result["messages"] += 1
                result["documents"] += len(r["doc_ids"])
                result["letters"].append(r)
        finally:
            try:
                imap.logout()
            except Exception:
                pass
        _state["last_error"] = None
    except Exception as e:
        _state["last_error"] = str(e)[:300]
        raise
    finally:
        _state["running"] = False
        _state["last_poll_at"] = datetime.now().isoformat(timespec="seconds")
        _poll_lock.release()
    _state["last_result"] = {k: result[k] for k in ("messages", "documents", "remaining")}
    log.info("mail poll: %s letters, %s documents, %.1fs", result["messages"], result["documents"],
             time.perf_counter() - started)
    return result


def _loop():
    while True:
        cfg = config()
        if cfg["enabled"] and configured(cfg):
            try:
                poll_once()
            except Exception as e:
                log.warning("mail poll failed: %s", e)
        time.sleep(cfg["interval"])


def start_poller():
    global _thread
    if _thread is None and config()["enabled"]:
        _thread = threading.Thread(target=_loop, name="mail-poller", daemon=True)
        _thread.start()
        log.info("mail poller started")
