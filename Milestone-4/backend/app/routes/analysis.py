
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.orm import Session
from PIL import Image

from app.database import get_db
from app.models.analysis import AnalysisHistory

router = APIRouter()

ALLOWED_ZONES = {"Zone A", "Zone B", "Zone C", "Zone D"}

BASE_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

model = None
model_error = None


def get_model():
    global model, model_error

    if model is not None:
        return model

    if model_error is not None:
        raise HTTPException(
            status_code=503,
            detail=f"PPE model could not load: {model_error}"
        )

    try:
        from ultralytics import YOLO

        model_path = BASE_DIR / "models" / "best.pt"

        if not model_path.exists():
            raise FileNotFoundError(
                f"Model file not found: {model_path}"
            )

        model = YOLO(str(model_path))
        return model

    except Exception as exc:
        model_error = str(exc)
        raise HTTPException(
            status_code=503,
            detail=f"PPE model could not load: {model_error}"
        )


@router.post("/analyze")
async def analyze_image(
    file: UploadFile = File(...),
    zone: str = Form(...),
    db: Session = Depends(get_db)
):
    if zone not in ALLOWED_ZONES:
        raise HTTPException(
            status_code=400,
            detail="Select a valid zone: Zone A, Zone B, Zone C or Zone D."
        )

    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected.")

    extension = Path(file.filename).suffix.lower()

    if extension not in {".jpg", ".jpeg", ".png"}:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG and PNG images are supported."
        )

    file_bytes = await file.read()

    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    saved_filename = f"{uuid.uuid4()}{extension}"
    saved_path = UPLOAD_DIR / saved_filename

    try:
        with open(saved_path, "wb") as output:
            output.write(file_bytes)

        with Image.open(saved_path) as image:
            image.verify()

        with Image.open(saved_path) as image:
            image = image.convert("RGB")

        yolo = get_model()
        results = yolo(str(saved_path), verbose=False)

        people_count = 0
        helmet_count = 0
        no_helmet_count = 0
        vest_count = 0

        names = yolo.names

        for result in results:
            if result.boxes is None:
                continue

            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = str(names[class_id]).lower().replace("_", "-")

                if class_name == "human":
                    people_count += 1
                elif class_name == "helmet":
                    helmet_count += 1
                elif class_name == "no-helmet":
                    no_helmet_count += 1
                elif class_name == "vest":
                    vest_count += 1

        total_detections = (
            people_count + helmet_count + no_helmet_count + vest_count
        )

        violation_count = no_helmet_count

        if people_count > 0:
            compliance_score = round(
                max(0, (people_count - no_helmet_count) / people_count * 100),
                2
            )
        else:
            compliance_score = 0.0

        history = AnalysisHistory(
            filename=file.filename,
            people_count=people_count,
            helmet_count=helmet_count,
            no_helmet_count=no_helmet_count,
            vest_count=vest_count,
            total_detections=total_detections,
            violation_count=violation_count,
            compliance_score=compliance_score,
            zone=zone,
            annotated_image=None
        )

        db.add(history)
        db.commit()
        db.refresh(history)

        return {
            "message": "Image analyzed successfully",
            "analysis_id": history.id,
            "filename": file.filename,
            "zone": zone,
            "people_count": people_count,
            "helmet_count": helmet_count,
            "no_helmet_count": no_helmet_count,
            "vest_count": vest_count,
            "total_detections": total_detections,
            "violation_count": violation_count,
            "compliance_score": compliance_score
        }

    except HTTPException:
        raise

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Image analysis failed: {str(exc)}"
        )

    finally:
        await file.close()
