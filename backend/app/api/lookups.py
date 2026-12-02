import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.wedding import Wedding


def get_wedding_or_404(db: Session, wedding_id: uuid.UUID) -> Wedding:
    wedding = db.get(Wedding, wedding_id)
    if wedding is None:
        raise HTTPException(status_code=404, detail="Wedding not found")
    return wedding