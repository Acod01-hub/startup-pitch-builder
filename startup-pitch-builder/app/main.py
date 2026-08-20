"""
Startup Pitch Builder — API entrypoint.

Converts a raw business description (plus optional reference decks) into
a 10-slide, investor-ready pitch outline using Google Cloud's Gemini
(Vertex AI) and Document AI.
"""
import logging
import uuid
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.models.schemas import DeckRequest, DeckResponse, SlideDraftUpdate
from app.services.docai_service import DocAIService
from app.services.firestore_service import FirestoreService
from app.services.gemini_service import GeminiService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pitch-builder")

app = FastAPI(
    title="Startup Pitch Builder",
    description="Turns a business idea into a 10-slide investor pitch deck outline.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)

gemini_service = GeminiService()
docai_service = DocAIService()
firestore_service = FirestoreService()


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/generate-deck", response_model=DeckResponse)
async def generate_deck(
    business_description: str = Form(...),
    reference_decks: Optional[List[UploadFile]] = File(None),
):
    """
    Core flow:
    1. Parse any uploaded reference decks with Document AI to extract
       structure/text (used as grounding context, not persisted).
    2. Send business description + extracted reference context to Gemini.
    3. Get back a structured 10-slide outline.
    4. Persist the session draft in Firestore so the user can edit later.
    """
    if not business_description or len(business_description.strip()) < 10:
        raise HTTPException(status_code=400, detail="Business description too short.")

    reference_context = ""
    if reference_decks:
        for deck in reference_decks:
            content = await deck.read()
            try:
                extracted_text = docai_service.parse_document(content, deck.content_type)
                reference_context += f"\n\n--- Reference: {deck.filename} ---\n{extracted_text}"
            except Exception as e:
                logger.warning(f"Document AI parsing failed for {deck.filename}: {e}")
                # Non-fatal: continue without this reference deck.
                continue

    session_id = str(uuid.uuid4())

    try:
        slides = gemini_service.generate_pitch_outline(
            business_description=business_description,
            reference_context=reference_context,
        )
    except Exception as e:
        logger.error(f"Gemini generation failed: {e}")
        raise HTTPException(status_code=502, detail="Failed to generate pitch outline.")

    firestore_service.save_session(
        session_id=session_id,
        business_description=business_description,
        slides=slides,
    )

    return DeckResponse(session_id=session_id, slides=slides)


@app.get("/api/deck/{session_id}", response_model=DeckResponse)
def get_deck(session_id: str):
    session = firestore_service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return DeckResponse(session_id=session_id, slides=session["slides"])


@app.patch("/api/deck/{session_id}/slide/{slide_index}")
def update_slide(session_id: str, slide_index: int, update: SlideDraftUpdate):
    session = firestore_service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    slides = session["slides"]
    if slide_index < 0 or slide_index >= len(slides):
        raise HTTPException(status_code=400, detail="Invalid slide index.")

    slides[slide_index]["title"] = update.title or slides[slide_index]["title"]
    slides[slide_index]["content"] = update.content or slides[slide_index]["content"]

    firestore_service.update_slides(session_id, slides)
    return JSONResponse(content={"status": "updated"})
