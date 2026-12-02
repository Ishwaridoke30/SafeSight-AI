
from fastapi import APIRouter, UploadFile, File, HTTPException
from pypdf import PdfReader
from docx import Document
from io import BytesIO
import re

from gemini_service import analyze_with_gemini

router = APIRouter(
    prefix="/documents",
    tags=["Document Intelligence"]
)

MAX_FILE_SIZE = 10 * 1024 * 1024


def local_safety_analysis(text: str) -> str:
    """Generate a preliminary safety report without an external AI API."""

    sentences = re.split(r'(?<=[.!?])\s+|\n+', text)
    sentences = [s.strip() for s in sentences if s.strip()]

    categories = {
        "PPE and protective equipment": [
            "helmet", "hard hat", "safety shoes",
            "gloves", "goggles", "protective equipment",
            "vest", "mask"
        ],
        "Fire and emergency safety": [
            "fire", "extinguisher", "emergency",
            "evacuation", "exit", "alarm"
        ],
        "Workplace hazards": [
            "hazard", "accident", "injury",
            "unsafe", "risk", "danger"
        ],
        "Housekeeping and workplace conditions": [
            "blocked", "obstruction", "slippery",
            "spill", "walkway", "housekeeping"
        ],
        "Training and compliance": [
            "training", "inspection", "compliance",
            "procedure", "regulation", "policy"
        ]
    }

    findings = []

    for category, keywords in categories.items():
        matches = []

        for sentence in sentences:
            if any(keyword in sentence.lower() for keyword in keywords):
                if sentence not in matches:
                    matches.append(sentence)

        if matches:
            findings.append(
                f"{category}:\n" +
                "\n".join(f"- {item}" for item in matches[:5])
            )

    if findings:
        findings_text = "\n\n".join(findings)
    else:
        findings_text = (
            "No specific safety-related keywords were identified "
            "by the local text analysis. This does not mean the "
            "workplace is risk-free."
        )

    return f"""
LOCAL WORKPLACE SAFETY DOCUMENT ANALYSIS

1. DOCUMENT SUMMARY
The uploaded document contains {len(text.split())} words.
Text extraction was completed successfully.

2. IMPORTANT SAFETY FINDINGS
{findings_text}

3. IDENTIFIED RISKS
The findings above contain terms that may indicate safety-related
issues. Each finding requires verification by a qualified
workplace safety professional.

4. COMPLIANCE OBSERVATIONS
The document was checked for basic safety-related terms.
Legal or regulatory compliance cannot be confirmed by this
keyword-based analysis alone.

5. RECOMMENDED ACTIONS
- Review each identified finding.
- Verify workplace conditions through an actual inspection.
- Check that appropriate PPE is available and used.
- Review emergency exits and fire safety arrangements.
- Maintain inspection and safety training records.
- Consult a qualified safety officer for corrective actions.

ANALYSIS METHOD
Local keyword-based analysis (Gemini API unavailable).

IMPORTANT
This is an automated preliminary review, not a certified
workplace safety audit.
"""


@router.post("/analyze")
async def analyze_document(file: UploadFile = File(...)):

    filename = file.filename or ""
    extension = filename.lower().rsplit(".", 1)[-1]

    if extension not in ["pdf", "docx"]:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are supported."
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 10 MB."
        )

    try:
        total_pages = None

        if extension == "pdf":
            reader = PdfReader(BytesIO(content))

            if reader.is_encrypted:
                raise HTTPException(
                    status_code=400,
                    detail="Encrypted PDFs are not supported."
                )

            total_pages = len(reader.pages)

            extracted_text = "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            )

        else:
            document = Document(BytesIO(content))

            extracted_text = "\n".join(
                paragraph.text
                for paragraph in document.paragraphs
            )

        if not extracted_text.strip():
            raise HTTPException(
                status_code=400,
                detail="No readable text found in document."
            )

        word_count = len(
            re.findall(r"\b[\w'-]+\b", extracted_text)
        )

        prompt = f"""
You are SafeSight AI Document Intelligence.

Analyze this workplace safety document.

Provide:
1. Document Summary
2. Important Safety Findings
3. Identified Risks
4. Compliance Observations
5. Recommended Actions

Clearly mention missing information.
Do not invent facts.

DOCUMENT CONTENT:
{extracted_text[:30000]}
"""

        # Try Gemini first
        try:
            result = analyze_with_gemini(prompt)

            if not result or "Gemini analysis failed" in result:
                raise RuntimeError(
                    "Gemini did not return a valid analysis."
                )

            analysis_source = "Gemini AI"

        except Exception as gemini_error:
            print(
                f"Gemini unavailable. Using local analysis: {gemini_error}"
            )

            result = local_safety_analysis(extracted_text)
            analysis_source = "Local Fallback Analysis"

        return {
            "success": True,
            "message": "Document analyzed successfully.",
            "file_name": filename,
            "total_pages": total_pages,
            "word_count": word_count,
            "extracted_text": extracted_text,
            "analysis_source": analysis_source,
            "analysis": result
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Document analysis failed: {str(e)}"
        )
