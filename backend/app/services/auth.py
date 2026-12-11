from sqlalchemy.orm import Session

from app.models.entities import User
from app.services.approvals import _get_demo_reviewer


def login_as_demo_reviewer(db: Session) -> User:
    try:
        reviewer = _get_demo_reviewer(db)
        db.commit()
        db.refresh(reviewer)
        return reviewer
    except Exception:
        db.rollback()
        raise
