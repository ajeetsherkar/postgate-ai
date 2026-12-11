from uuid import UUID

from app.core.database import SessionLocal
from app.services.publishing import process_publish_job


def execute_publish_job(job_id: str) -> dict:
    db = SessionLocal()

    try:
        job = process_publish_job(db, UUID(job_id))

        return {
            "job_id": str(job.id),
            "status": job.status.value,
            "attempts": job.attempts,
            "platform": job.platform.value,
        }
    finally:
        db.close()
