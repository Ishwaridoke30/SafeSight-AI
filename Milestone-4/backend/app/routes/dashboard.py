
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.database import get_db
from app.models.analysis import AnalysisHistory

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):

    total_sessions = db.query(AnalysisHistory).count()

    total_people = db.query(
        func.coalesce(func.sum(AnalysisHistory.people_count), 0)
    ).scalar()

    total_helmets = db.query(
        func.coalesce(func.sum(AnalysisHistory.helmet_count), 0)
    ).scalar()

    total_violations = db.query(
        func.coalesce(func.sum(AnalysisHistory.violation_count), 0)
    ).scalar()

    total_detections = db.query(
        func.coalesce(func.sum(AnalysisHistory.total_detections), 0)
    ).scalar()

    recent_records = (
        db.query(AnalysisHistory)
        .order_by(desc(AnalysisHistory.id))
        .limit(10)
        .all()
    )

    recent_activity = []

    for record in recent_records:
        recent_activity.append({
            "analysis_id": record.id,
            "filename": record.filename,
            "people_count": record.people_count,
            "helmet_count": record.helmet_count,
            "violation_count": record.violation_count,
            "created_at": (
                record.created_at.isoformat()
                if record.created_at else None
            )
        })

    return {
        "total_sessions": total_sessions,
        "total_people": total_people,
        "total_helmets": total_helmets,
        "total_violations": total_violations,
        "total_detections": total_detections,
        "recent_activity": recent_activity
    }


@router.get("/violations")
def get_violation_reports(db: Session = Depends(get_db)):

    records = (
        db.query(AnalysisHistory)
        .filter(AnalysisHistory.violation_count > 0)
        .order_by(desc(AnalysisHistory.id))
        .all()
    )

    reports = []

    for record in records:
        reports.append({
            "analysis_id": record.id,
            "filename": record.filename,
            "people_count": record.people_count,
            "helmet_count": record.helmet_count,
            "no_helmet_count": record.no_helmet_count,
            "violation_count": record.violation_count,
            "created_at": (
                record.created_at.isoformat()
                if record.created_at else None
            )
        })

    return {
        "total_violation_records": len(reports),
        "reports": reports
    }
