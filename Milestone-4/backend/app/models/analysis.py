from sqlalchemy import Column, Integer, String, DateTime, Float
from sqlalchemy.sql import func

from app.database import Base


class AnalysisHistory(Base):
    __tablename__ = "analysis_history"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)

    people_count = Column(Integer, default=0)
    helmet_count = Column(Integer, default=0)
    no_helmet_count = Column(Integer, default=0)
    vest_count = Column(Integer, default=0)
    total_detections = Column(Integer, default=0)
    violation_count = Column(Integer, default=0)

    compliance_score = Column(Float, nullable=True)
    zone = Column(String(20), nullable=True)

    annotated_image = Column(String(500), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )