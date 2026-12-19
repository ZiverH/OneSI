from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import Department
from backend.serializers import dept_full

router = APIRouter()


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)):
    return [dept_full(d) for d in db.scalars(select(Department).order_by(Department.id))]
