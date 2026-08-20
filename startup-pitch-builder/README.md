# Startup Pitch Builder

Turns a rough business description into a fundable, investor-ready
10-slide pitch structure — built entirely on Google Cloud Platform.

## Problem

Early-stage founders need a fundable pitch deck fast but often lack
design or VC-narrative experience. This tool converts a short business
description (plus optional reference decks for style/structure) into an
editable 10-slide outline in minutes.

## Architecture

```
 User (browser)
      │
      ▼
 Cloud Run (FastAPI app)
      │
      ├──▶ Document AI ──▶ extracts text/layout from uploaded reference decks
      │                     (transient — never persisted)
      │
      ├──▶ Vertex AI (Gemini) ──▶ generates the 10-slide outline using the
      │                            business description + extracted reference
      │                            context as grounding
      │
      └──▶ Firestore ──▶ stores the session draft (slides, description)
                           so the user can revisit/edit it
```

**GCP services used:** Vertex AI (Gemini), Document AI, Cloud Firestore,
Cloud Run, Cloud Storage (optional, for larger file uploads — see Notes).

## Project structure

```
startup-pitch-builder/
├── app/
│   ├── main.py                  # FastAPI routes
│   ├── models/schemas.py        # Pydantic request/response models
│   └── services/
│       ├── gemini_service.py    # Vertex AI Gemini integration
│       ├── docai_service.py     # Document AI integration
│       └── firestore_service.py # Firestore persistence
├── frontend/index.html          # Minimal single-page UI
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Local setup

1. **Prerequisites**
   - Python 3.11+
   - A GCP project with these APIs enabled: Vertex AI, Document AI, Firestore
   - A Document AI processor created (Form Parser or OCR processor works
     for extracting reference deck text)
   - `gcloud auth application-default login` run locally, or a service
     account key with Vertex AI User + Document AI API User + Firestore
     User roles

2. **Install dependencies**
   ```bash
   python -m venv venv && source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   # fill in GCP_PROJECT_ID, DOCAI_PROCESSOR_ID, etc.
   export $(cat .env | xargs)
   ```

4. **Run locally**
   ```bash
   uvicorn app.main:app --reload --port 8080
   ```
   Open `frontend/index.html` in a browser (or serve it statically) and
   point it at `http://localhost:8080`.

## Deploy to Cloud Run

```bash
gcloud builds submit --tag gcr.io/$GCP_PROJECT_ID/pitch-builder

gcloud run deploy pitch-builder \
  --image gcr.io/$GCP_PROJECT_ID/pitch-builder \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GCP_PROJECT_ID=$GCP_PROJECT_ID,GCP_LOCATION=us-central1,DOCAI_PROCESSOR_ID=$DOCAI_PROCESSOR_ID,DOCAI_LOCATION=us
```

## API

| Method | Path | Description |
|---|---|---|
| POST | `/api/generate-deck` | Generates a 10-slide outline from a business description (+ optional reference deck files) |
| GET | `/api/deck/{session_id}` | Fetches a saved session draft |
| PATCH | `/api/deck/{session_id}/slide/{slide_index}` | Edits a single slide's title/content |
| GET | `/health` | Health check |

## Why Document AI (not raw OCR)

Reference decks can arrive in arbitrary layouts (PDF exports of PPTX,
scanned images, etc.). Document AI reliably extracts structured
text/layout across these formats, giving Gemini cleaner grounding
context than naive OCR or manual parsing would.

## Edge cases handled

- **Auth:** no auth beyond a per-session token — this is a single-user,
  ephemeral-draft tool, not multi-tenant SaaS.
- **Privacy:** uploaded reference decks are parsed in-memory and never
  written to disk or Firestore; only the generated slide text is stored,
  and sessions expire after 24 hours.
- **Scale/cost:** Gemini calls are the main cost driver — add a rate
  limiter (e.g. Cloud Armor or a simple in-memory/Firestore-backed
  limiter) before public launch.
- **Malformed uploads:** unsupported file types are skipped gracefully
  rather than failing the whole request.

## Notes / possible extensions

- For files >~20MB, route uploads through Cloud Storage first and pass
  a GCS URI to Document AI instead of raw bytes.
- Add Firebase Auth if this needs to support real user accounts instead
  of anonymous sessions.
- Export generated slides to actual `.pptx` using `python-pptx`.
