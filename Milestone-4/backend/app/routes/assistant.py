
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.safety_graph import ask_safety_assistant


router = APIRouter(
    prefix="/assistant",
    tags=["AI Safety Assistant"]
)


class AssistantRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    document_context: Optional[str] = Field(
        default=None,
        max_length=20000
    )


@router.post("/ask")
def ask_assistant(request: AssistantRequest):
    try:
        result = ask_safety_assistant(
            query=request.query,
            document_context=request.document_context
        )

        return result

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="The safety assistant could not process this request."
        ) from error
