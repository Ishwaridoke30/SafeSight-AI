from datetime import date, datetime, timedelta
from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.analysis import AnalysisHistory

router = APIRouter(
    prefix="/analytics",
    tags=["Advanced Analytics"]
)


@router.get("/advanced")
def get_advanced_analytics(db: Session = Depends(get_db)):

    records = (
        db.query(AnalysisHistory)
        .order_by(AnalysisHistory.created_at.asc())
        .all()
    )

    total_violations = sum(r.violation_count or 0 for r in records)
    total_people = sum(r.people_count or 0 for r in records)
    total_no_helmet = sum(r.no_helmet_count or 0 for r in records)

    compliance_rate = (
        round(max(0, (total_people - total_no_helmet)
                  / total_people * 100), 2)
        if total_people else 0
    )

    # Actual zone-wise analytics
    zone_stats = {}

    for record in records:
        if record.zone:
            zone = record.zone
            if zone not in zone_stats:
                zone_stats[zone] = {
                    "zone": zone,
                    "analysis_count": 0,
                    "people_count": 0,
                    "violation_count": 0
                }

            zone_stats[zone]["analysis_count"] += 1
            zone_stats[zone]["people_count"] += record.people_count or 0
            zone_stats[zone]["violation_count"] += record.violation_count or 0

    zone_ranking = sorted(
        zone_stats.values(),
        key=lambda item: item["violation_count"],
        reverse=True
    )

    # Historical daily violations across all available records
    historical = defaultdict(int)

    for record in records:
        if record.created_at:
            day = record.created_at.date().isoformat()
            historical[day] += record.violation_count or 0

    historical_trend = [
        {"date": day, "value": value}
        for day, value in sorted(historical.items())
    ]

    # Last 7 calendar days
    today = date.today()
    daily = {}

    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        daily[day.isoformat()] = historical.get(day.isoformat(), 0)

    values = list(daily.values())
    moving_average = []

    for index, (day, value) in enumerate(daily.items()):
        window = values[max(0, index - 6):index + 1]
        moving_average.append({
            "date": day,
            "value": round(sum(window) / len(window), 2)
        })

    # Anomaly detection on the last 7 days
    mean_value = sum(values) / len(values)
    variance = sum((v - mean_value) ** 2 for v in values) / len(values)
    threshold = mean_value + 2 * (variance ** 0.5)

    anomalies = [
        {"date": day, "value": value}
        for day, value in daily.items()
        if value > threshold and value > 0
    ]

    # Simple linear trend forecast
    n = len(values)
    x_mean = (n - 1) / 2
    denominator = sum((x - x_mean) ** 2 for x in range(n))

    slope = (
        sum((x - x_mean) * (values[x] - mean_value)
            for x in range(n)) / denominator
        if denominator else 0
    )

    intercept = mean_value - slope * x_mean
    forecast = []

    for step in range(1, 8):
        predicted = max(0, intercept + slope * (n - 1 + step))
        forecast.append({
            "date": (today + timedelta(days=step)).isoformat(),
            "value": round(predicted, 2)
        })

    return {
        "ppe_compliance_rate": compliance_rate,
        "total_violations": total_violations,
        "average_closure_time_hours": None,
        "high_severity_incidents": None,
        "critical_incidents": None,
        "zone_ranking": zone_ranking,
        "camera_ranking": [],
        "historical_violation_trend": historical_trend,
        "moving_average_7_days": moving_average,
        "anomalies": anomalies,
        "forecast_7_days": forecast,
        "analytics_note": (
            "Historical trend includes all dated analysis records. "
            "Moving average and forecast use the latest seven calendar days. "
            "Zone ranking uses actual zone-tagged records only. "
            "Camera analytics require camera identifiers, which are not configured."
        )
    }
