from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from db import Base, engine, get_db
from extraction import pdf_to_text
from graph import rca_graph
from models import Investigation


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Attempts to create database tables on startup.
    Logs clear instructions if database connection cannot be established.
    """
    try:
        Base.metadata.create_all(bind=engine)
        print("Database tables initialized successfully.")
    except Exception as e:
        print(
            "\n" + "=" * 60 + "\n"
            "[DATABASE CONNECTION NOTICE]\n"
            f"Could not connect to database on startup: {e}\n"
            "If PostgreSQL is not running or credentials are placeholder,\n"
            "please configure DATABASE_URL in D:\\PharmaRCA\\backend\\.env\n"
            "=" * 60 + "\n"
        )
    yield


app = FastAPI(title="RCA Module", lifespan=lifespan)

# Configure CORS to permit the frontend running on Vite (default port 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------

class AnalyzeRequest(BaseModel):
    text: str = Field(..., description="Deviation or investigation source text")


class InvestigationForm(BaseModel):
    title: Optional[str] = None
    batch_number: Optional[str] = None
    product_name: Optional[str] = None
    process_stage: Optional[str] = None
    equipment: Optional[str] = None
    date_of_occurrence: Optional[str] = None
    severity: Optional[str] = None
    description: Optional[str] = None
    immediate_action: Optional[str] = None


class InvestigationPayload(BaseModel):
    model_config = {"extra": "allow"}

    # Support either nested 'form' or top-level form fields
    form: Optional[InvestigationForm] = None
    title: Optional[str] = None
    batch_number: Optional[str] = None
    product_name: Optional[str] = None
    process_stage: Optional[str] = None
    equipment: Optional[str] = None
    date_of_occurrence: Optional[str] = None
    severity: Optional[str] = None
    description: Optional[str] = None
    immediate_action: Optional[str] = None

    # AI RCA analysis sections
    five_whys: Optional[Any] = None
    fishbone: Optional[Any] = None
    root_causes: Optional[Any] = None
    contributing_factors: Optional[Any] = None
    missing_evidence: Optional[Any] = None
    capa: Optional[Any] = None

    source_text: Optional[str] = None
    status: Optional[str] = "saved"


MAX_PDF_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


# ---------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------

@app.post("/api/extract-text")
async def extract_text(file: UploadFile = File(...)):
    """
    Accepts an uploaded PDF deviation report, extracts all text using pdfplumber,
    and returns {"text": ...}. Rejects non-PDF files with HTTP 400.
    Rejects files exceeding 10 MB with HTTP 400.
    If the PDF yields no text (e.g. scanned/image PDF), returns HTTP 400 with 'No text found in this PDF'.
    """
    filename = file.filename or ""
    content_type = file.content_type or ""

    if not filename.lower().endswith(".pdf") and content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Only PDF files (.pdf) are accepted."
        )

    try:
        file_bytes = await file.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read uploaded file: {str(e)}"
        )

    if len(file_bytes) > MAX_PDF_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File size exceeds 10 MB limit (received {len(file_bytes)} bytes)."
        )

    try:
        extracted = pdf_to_text(file_bytes)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to extract text from PDF: {str(e)}"
        )

    if not extracted or not extracted.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No text found in this PDF"
        )

    return {"text": extracted}


@app.post("/api/analyze")
def analyze_deviation(payload: AnalyzeRequest):
    """
    Runs the multi-node LangGraph RCA workflow on the deviation text.
    Rejects empty or <30 character text with HTTP 400 and a clear message.
    Returns HTTP 502 Bad Gateway if Groq LLM inference or JSON parsing fails.
    """
    source_text = (payload.text or "").strip()
    if not source_text or len(source_text) < 30:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source text cannot be empty and must be at least 30 characters long."
        )

    try:
        result = rca_graph.invoke({"source_text": source_text})
        return result
    except HTTPException:
        raise
    except Exception as e:
        err = str(e)
        if "__RATE_LIMITED__" in err:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="AI daily limit reached. Please try again later."
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Groq analysis error: {err}"
        )


@app.post("/api/investigations", status_code=status.HTTP_201_CREATED)
def create_investigation(payload: InvestigationPayload, db: Session = Depends(get_db)):
    """
    Saves an investigation including basic form fields, all AI analysis sections,
    and source text. Auto-generates an rca_number (e.g. RCA-00001) from the record id
    and marks status as 'saved'.
    """
    form = payload.form or InvestigationForm()
    title = payload.title if payload.title is not None else form.title
    batch_number = payload.batch_number if payload.batch_number is not None else form.batch_number
    product_name = payload.product_name if payload.product_name is not None else form.product_name
    process_stage = payload.process_stage if payload.process_stage is not None else form.process_stage
    equipment = payload.equipment if payload.equipment is not None else form.equipment
    date_of_occurrence = payload.date_of_occurrence if payload.date_of_occurrence is not None else form.date_of_occurrence
    severity = payload.severity if payload.severity is not None else form.severity
    description = payload.description if payload.description is not None else form.description
    immediate_action = payload.immediate_action if payload.immediate_action is not None else form.immediate_action

    try:
        investigation = Investigation(
            title=title,
            batch_number=batch_number,
            product_name=product_name,
            process_stage=process_stage,
            equipment=equipment,
            date_of_occurrence=date_of_occurrence,
            severity=severity,
            description=description,
            immediate_action=immediate_action,
            five_whys=payload.five_whys,
            fishbone=payload.fishbone,
            root_causes=payload.root_causes,
            contributing_factors=payload.contributing_factors,
            missing_evidence=payload.missing_evidence,
            capa=payload.capa,
            source_text=payload.source_text,
            status="saved"
        )
        db.add(investigation)
        db.commit()
        db.refresh(investigation)

        # Generate unique RCA number formatted as RCA-00001
        investigation.rca_number = f"RCA-{investigation.id:05d}"
        db.commit()
        db.refresh(investigation)

        return investigation
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while creating investigation: {str(e)}"
        )


@app.put("/api/investigations/{investigation_id}")
def update_investigation(
    investigation_id: int,
    payload: InvestigationPayload,
    db: Session = Depends(get_db)
):
    """
    Updates an existing investigation by ID. Returns HTTP 404 if not found.
    """
    try:
        investigation = db.query(Investigation).filter(Investigation.id == investigation_id).first()
        if not investigation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Investigation with ID {investigation_id} not found."
            )

        form = payload.form or InvestigationForm()

        title = payload.title if payload.title is not None else form.title
        if title is not None:
            investigation.title = title

        batch_number = payload.batch_number if payload.batch_number is not None else form.batch_number
        if batch_number is not None:
            investigation.batch_number = batch_number

        product_name = payload.product_name if payload.product_name is not None else form.product_name
        if product_name is not None:
            investigation.product_name = product_name

        process_stage = payload.process_stage if payload.process_stage is not None else form.process_stage
        if process_stage is not None:
            investigation.process_stage = process_stage

        equipment = payload.equipment if payload.equipment is not None else form.equipment
        if equipment is not None:
            investigation.equipment = equipment

        date_of_occurrence = payload.date_of_occurrence if payload.date_of_occurrence is not None else form.date_of_occurrence
        if date_of_occurrence is not None:
            investigation.date_of_occurrence = date_of_occurrence

        severity = payload.severity if payload.severity is not None else form.severity
        if severity is not None:
            investigation.severity = severity

        description = payload.description if payload.description is not None else form.description
        if description is not None:
            investigation.description = description

        immediate_action = payload.immediate_action if payload.immediate_action is not None else form.immediate_action
        if immediate_action is not None:
            investigation.immediate_action = immediate_action

        # Update JSONB sections if provided
        if payload.five_whys is not None:
            investigation.five_whys = payload.five_whys
        if payload.fishbone is not None:
            investigation.fishbone = payload.fishbone
        if payload.root_causes is not None:
            investigation.root_causes = payload.root_causes
        if payload.contributing_factors is not None:
            investigation.contributing_factors = payload.contributing_factors
        if payload.missing_evidence is not None:
            investigation.missing_evidence = payload.missing_evidence
        if payload.capa is not None:
            investigation.capa = payload.capa
        if payload.source_text is not None:
            investigation.source_text = payload.source_text
        if payload.status is not None:
            investigation.status = payload.status

        db.commit()
        db.refresh(investigation)
        return investigation
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while updating investigation: {str(e)}"
        )


@app.get("/api/investigations")
def list_investigations(db: Session = Depends(get_db)):
    """
    Returns a list of all investigations, ordered newest first.
    """
    try:
        return db.query(Investigation).order_by(Investigation.created_at.desc(), Investigation.id.desc()).all()
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while listing investigations: {str(e)}"
        )


@app.get("/api/investigations/{investigation_id}")
def get_investigation(investigation_id: int, db: Session = Depends(get_db)):
    """
    Retrieves a single investigation by ID. Returns HTTP 404 if not found.
    """
    try:
        investigation = db.query(Investigation).filter(Investigation.id == investigation_id).first()
        if not investigation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Investigation with ID {investigation_id} not found."
            )
        return investigation
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while retrieving investigation: {str(e)}"
        )
