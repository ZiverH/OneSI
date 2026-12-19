from fastapi import APIRouter, HTTPException

from backend import mail_intake

router = APIRouter(prefix="/mail")


@router.get("/status")
def mail_status():
    return mail_intake.status()


@router.post("/poll")
def mail_poll():
    try:
        return mail_intake.poll_once()
    except Exception as e:
        raise HTTPException(400 if not mail_intake.configured() else 502, f"E-poçt xətası: {e}")
