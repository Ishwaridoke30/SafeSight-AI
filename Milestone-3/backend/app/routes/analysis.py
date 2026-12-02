
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np

from fastapi import APIRouter, File, HTTPException, UploadFile
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models.analysis import AnalysisHistory

router = APIRouter(prefix="/analysis", tags=["PPE Analysis"])

# Backend paths
BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BASE_DIR / "models" / "best.pt"
UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# Load model only when PPE analysis is requested
model = None
model_error = None


def get_model():
    global model, model_error

    if model is not None:
        return model

    if model_error is not None:
        raise HTTPException(
            status_code=503,
            detail=f"PPE model is unavailable: {model_error}"
        )

    if not MODEL_PATH.exists():
        model_error = f"Model file not found: {MODEL_PATH}"
        raise HTTPException(status_code=503, detail=model_error)

    try:
        from ultralytics import YOLO
        model = YOLO(str(MODEL_PATH))
        return model

    except Exception as exc:
        model_error = str(exc)
        raise HTTPException(
            status_code=503,
            detail=f"PPE model could not load: {model_error}"
        )


@router.post("/analyze")
async def analyze_image(file: UploadFile = File(...)):

    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG, PNG and WEBP images are allowed."
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    if len(image_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Image size must not exceed 10 MB."
        )

    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if image is None:
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded image."
        )

    # Load YOLO only when this endpoint is used
    active_model = get_model()

    try:
        results = active_model.predict(
            image,
            conf=0.25,
            verbose=False
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Image analysis failed: {str(exc)}"
        )

    result = results[0]

    counts = {
        str(name).lower(): 0
        for name in active_model.names.values()
    }

    detections = []

    if result.boxes is not None:
        for box in result.boxes:
            class_id = int(box.cls.item())
            confidence = float(box.conf.item())
            class_name = str(
                active_model.names[class_id]
            ).lower()

            counts[class_name] = counts.get(class_name, 0) + 1

            detections.append({
                "class_name": class_name,
                "confidence": round(confidence, 4)
            })

    # Save annotated image
    annotated_image = result.plot()
    image_id = uuid4().hex
    annotated_filename = f"{image_id}_annotated.jpg"
    annotated_path = UPLOAD_DIR / annotated_filename

    if not cv2.imwrite(str(annotated_path), annotated_image):
        raise HTTPException(
            status_code=500,
            detail="Could not save annotated image."
        )

    people_count = counts.get("human", 0)
    helmet_count = counts.get("helmet", 0)
    no_helmet_count = counts.get("no-helmet", 0)
    vest_count = counts.get("vest", 0)
    violation_count = no_helmet_count
    total_detections = len(detections)

    db = SessionLocal()

    try:
        history = AnalysisHistory(
            filename=file.filename or "uploaded-image",
            people_count=people_count,
            helmet_count=helmet_count,
            no_helmet_count=no_helmet_count,
            vest_count=vest_count,
            total_detections=total_detections,
            violation_count=violation_count,
            compliance_score=None,
            annotated_image=annotated_filename
        )

        db.add(history)
        db.commit()
        db.refresh(history)

        analysis_id = history.id

    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save analysis history to database."
        ) from exc

    finally:
        db.close()

    return {
        "analysis_id": analysis_id,
        "message": "PPE image analysis successful and saved",
        "filename": file.filename,
        "total_detections": total_detections,
        "people_count": people_count,
        "helmet_count": helmet_count,
        "no_helmet_count": no_helmet_count,
        "vest_count": vest_count,
        "violation_count": violation_count,
        "class_counts": counts,
        "detections": detections,
        "annotated_image_url": f"/uploads/{annotated_filename}"
    }
