from typing import Literal, Optional

from pydantic import BaseModel, Field

DocType = Literal[
    "rəsmi məktub", "ərizə", "hesab-faktura", "müqavilə",
    "şikayət", "əmr", "sorğu", "digər",
]

STATUS_RECEIVED = "Daxil oldu"
STATUS_REVIEW = "Yoxlamada"
STATUS_ROUTED = "Yönləndirildi"
STATUS_IN_PROGRESS = "İcrada"
STATUS_CLOSED = "Bağlandı"
STATUS_REJECTED = "Rədd edildi"  # not a university document: fake, empty, broken or unrelated
STATUSES = [STATUS_RECEIVED, STATUS_REVIEW, STATUS_ROUTED, STATUS_IN_PROGRESS, STATUS_CLOSED, STATUS_REJECTED]


class CoDepartment(BaseModel):
    code: str
    role: str = "məlumat üçün"  # "icra üçün" | "məlumat üçün"
    reason_az: str = ""


class DocAnalysis(BaseModel):
    doc_type: DocType
    sender: Optional[str] = None
    doc_number: Optional[str] = None
    doc_date: Optional[str] = Field(None, description="YYYY-MM-DD or null")
    subject: str
    deadline: Optional[str] = Field(None, description="YYYY-MM-DD or null")
    amount: Optional[float] = None
    department_code: str
    reason_az: str
    summary_az: str
    confidence: float = Field(description="0.0 - 1.0")
    department_code_alt: Optional[str] = None
    confidence_alt: Optional[float] = 0.0  # models sometimes send null when there is no runner-up
    readable: bool = True
    relevant: bool = True
    co_departments: list[CoDepartment] = Field(default_factory=list)
