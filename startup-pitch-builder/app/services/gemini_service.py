"""
Wraps Vertex AI's Gemini model to turn a business description (plus
optional reference-deck context extracted via Document AI) into a
structured 10-slide pitch outline.
"""
import json
import logging
import os
from typing import List

import vertexai
from vertexai.generative_models import GenerativeModel

logger = logging.getLogger("pitch-builder.gemini")

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "your-gcp-project-id")
LOCATION = os.environ.get("GCP_LOCATION", "us-central1")
MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-1.5-pro")

SLIDE_TITLES = [
    "Cover",
    "Problem",
    "Solution",
    "Product",
    "Market Opportunity",
    "Business Model",
    "Traction",
    "Competition",
    "Team",
    "The Ask",
]

SYSTEM_PROMPT = """You are an expert startup pitch consultant. Given a raw
business description and optional reference deck context, produce a
10-slide investor pitch outline. Respond ONLY with valid JSON — no markdown
fences, no commentary — matching this schema:

{
  "slides": [
    {"index": 0, "title": "Cover", "content": "..."},
    ...
  ]
}

There must be exactly 10 slides, in this order:
Cover, Problem, Solution, Product, Market Opportunity, Business Model,
Traction, Competition, Team, The Ask.

Each "content" field should be 2-4 concise bullet points (as a single
string with newline separators), written for investors — punchy,
specific, no fluff.
"""


class GeminiService:
    def __init__(self):
        vertexai.init(project=PROJECT_ID, location=LOCATION)
        self.model = GenerativeModel(MODEL_NAME, system_instruction=[SYSTEM_PROMPT])

    def generate_pitch_outline(
        self, business_description: str, reference_context: str = ""
    ) -> List[dict]:
        prompt = f"Business description:\n{business_description}\n"
        if reference_context:
            prompt += f"\nReference deck context (for style/structure guidance only):\n{reference_context}\n"

        response = self.model.generate_content(
            prompt,
            generation_config={
                "temperature": 0.4,
                "max_output_tokens": 2048,
                "response_mime_type": "application/json",
            },
        )

        raw_text = response.text.strip()
        try:
            parsed = json.loads(raw_text)
            slides = parsed["slides"]
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to parse Gemini response: {e}\nRaw: {raw_text}")
            # Fallback: return empty-content skeleton so the UI doesn't break.
            slides = [
                {"index": i, "title": title, "content": ""}
                for i, title in enumerate(SLIDE_TITLES)
            ]

        if len(slides) != 10:
            logger.warning(f"Expected 10 slides, got {len(slides)}. Padding/truncating.")
            slides = self._normalize_slide_count(slides)

        return slides

    @staticmethod
    def _normalize_slide_count(slides: List[dict]) -> List[dict]:
        slides = slides[:10]
        while len(slides) < 10:
            i = len(slides)
            slides.append({"index": i, "title": SLIDE_TITLES[i], "content": ""})
        return slides
