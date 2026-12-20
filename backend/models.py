from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from backend.db import Base


def now() -> datetime:
    return datetime.now()


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name_az: Mapped[str] = mapped_column(String(200))
    description_az: Mapped[Optional[str]] = mapped_column(Text)
    responsible_name: Mapped[Optional[str]] = mapped_column(String(200))
    responsible_contact: Mapped[Optional[str]] = mapped_column(String(200))


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_path: Mapped[str] = mapped_column(String(500))
    original_name: Mapped[str] = mapped_column(String(300))
    mime: Mapped[Optional[str]] = mapped_column(String(100))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    doc_type: Mapped[Optional[str]] = mapped_column(String(50))
    sender: Mapped[Optional[str]] = mapped_column(String(300))
    doc_number: Mapped[Optional[str]] = mapped_column(String(100))
    doc_date: Mapped[Optional[date]] = mapped_column(Date)
    subject: Mapped[Optional[str]] = mapped_column(Text)
    deadline: Mapped[Optional[date]] = mapped_column(Date)
    amount: Mapped[Optional[float]] = mapped_column(Float)
    summary_az: Mapped[Optional[str]] = mapped_column(Text)
    department_id: Mapped[Optional[int]] = mapped_column(ForeignKey("departments.id"))
    ai_department_id: Mapped[Optional[int]] = mapped_column(ForeignKey("departments.id"))
    ai_reason_az: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(30), index=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(100))
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer)
    input_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float)
    file_sha256: Mapped[Optional[str]] = mapped_column(String(64), index=True)  # same content = duplicate
    file_data: Mapped[Optional[bytes]] = deferred(mapped_column(LargeBinary))  # copy in the DB: hosting disks are wiped on redeploy
    error: Mapped[Optional[str]] = mapped_column(Text)
    raw_ai_json: Mapped[Optional[str]] = mapped_column(Text)
    scoring_json: Mapped[Optional[str]] = mapped_column(Text)  # confidence breakdown (ai.scoring)
    source: Mapped[Optional[str]] = mapped_column(String(30))  # how it arrived: "E-poçt"; null = uploaded
    source_ref: Mapped[Optional[str]] = mapped_column(String(500), index=True)  # email Message-ID
    source_from: Mapped[Optional[str]] = mapped_column(String(300))

    department: Mapped[Optional[Department]] = relationship(foreign_keys=[department_id])
    ai_department: Mapped[Optional[Department]] = relationship(foreign_keys=[ai_department_id])
    history: Mapped[list["History"]] = relationship(
        back_populates="document", order_by="History.at", cascade="all, delete-orphan"
    )
    co_links: Mapped[list["DocumentDepartment"]] = relationship(
        back_populates="document", order_by="DocumentDepartment.id", cascade="all, delete-orphan"
    )


class DocumentDepartment(Base):
    """Co-executor: another department that also gets the document (the main one is documents.department_id)."""
    __tablename__ = "document_departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    role: Mapped[str] = mapped_column(String(30))  # "icra üçün" | "məlumat üçün"
    source: Mapped[str] = mapped_column(String(20))  # "mətn" | "Sİ" | "operator"
    reason_az: Mapped[Optional[str]] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime, default=now)

    document: Mapped["Document"] = relationship(back_populates="co_links")
    department: Mapped[Department] = relationship()


class History(Base):
    __tablename__ = "history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=now)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(200))
    old_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)

    document: Mapped[Document] = relationship(back_populates="history")


class MailState(Base):
    """Last processed IMAP UID per mailbox folder, so letters already opened in Gmail are not skipped."""
    __tablename__ = "mail_state"

    key: Mapped[str] = mapped_column(String(300), primary_key=True)  # user|folder|uidvalidity
    last_uid: Mapped[int] = mapped_column(Integer)
    at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class Correction(Base):
    __tablename__ = "corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    ai_department_id: Mapped[Optional[int]] = mapped_column(ForeignKey("departments.id"))
    correct_department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    comment: Mapped[Optional[str]] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime, default=now)


class User(Base):
    """Employee profile. role: rector | registrar | head | employee."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), index=True)
    unit_name: Mapped[Optional[str]] = mapped_column(String(300))
    department_id: Mapped[Optional[int]] = mapped_column(ForeignKey("departments.id"))
    role: Mapped[str] = mapped_column(String(20), default="employee")

    department: Mapped[Optional[Department]] = relationship()


class Assignment(Base):
    """One forwarding step: from_user sends the document to to_user (like «İcra üçün» in the DMS card)."""
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    from_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    to_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(100))
    comment: Mapped[Optional[str]] = mapped_column(Text)
    followed_ai: Mapped[Optional[bool]] = mapped_column(default=None)
    at: Mapped[datetime] = mapped_column(DateTime, default=now)
    done_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    from_user: Mapped[Optional[User]] = relationship(foreign_keys=[from_user_id])
    to_user: Mapped[User] = relationship(foreign_keys=[to_user_id])
    document: Mapped[Document] = relationship()
