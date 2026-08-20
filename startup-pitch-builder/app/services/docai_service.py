"""
Wraps Google Cloud Document AI to extract text/layout from uploaded
reference decks (PDF or PPTX-exported-as-PDF). Extracted text is used as
transient grounding context for Gemini and is never persisted to disk
or Firestore.
"""
import logging
import os

from google.api_core.client_options import ClientOptions
from google.cloud import documentai

logger = logging.getLogger("pitch-builder.docai")

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "your-gcp-project-id")
LOCATION = os.environ.get("DOCAI_LOCATION", "us")  # e.g. "us" or "eu"
PROCESSOR_ID = os.environ.get("DOCAI_PROCESSOR_ID", "your-processor-id")

# Document AI only accepts a limited set of mime types for OCR/layout parsing.
SUPPORTED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/tiff",
}


class DocAIService:
    def __init__(self):
        self.client = documentai.DocumentProcessorServiceClient(
            client_options=ClientOptions(
                api_endpoint=f"{LOCATION}-documentai.googleapis.com"
            )
        )
        self.processor_name = self.client.processor_path(
            PROJECT_ID, LOCATION, PROCESSOR_ID
        )

    def parse_document(self, file_content: bytes, mime_type: str) -> str:
        if mime_type not in SUPPORTED_MIME_TYPES:
            logger.info(
                f"mime_type {mime_type} not directly supported by this processor; "
                "convert to PDF before upload for best results."
            )

        raw_document = documentai.RawDocument(
            content=file_content, mime_type=mime_type or "application/pdf"
        )
        request = documentai.ProcessRequest(
            name=self.processor_name, raw_document=raw_document
        )

        result = self.client.process_document(request=request)
        document = result.document

        return document.text or ""
