"""
Firestore persistence for pitch deck sessions/drafts.

Sessions are keyed by a randomly generated session_id (no auth beyond
this token, per the audition's stated edge-case handling — this is a
single-user, ephemeral-draft product, not a multi-tenant SaaS).
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from google.cloud import firestore

logger = logging.getLogger("pitch-builder.firestore")

COLLECTION = "pitch_sessions"
SESSION_TTL_HOURS = 24  # drafts expire; nothing is kept long-term


class FirestoreService:
    def __init__(self):
        self.db = firestore.Client()

    def save_session(
        self, session_id: str, business_description: str, slides: List[dict]
    ) -> None:
        doc_ref = self.db.collection(COLLECTION).document(session_id)
        doc_ref.set(
            {
                "business_description": business_description,
                "slides": slides,
                "created_at": datetime.now(timezone.utc),
                "expires_at": datetime.now(timezone.utc) + timedelta(hours=SESSION_TTL_HOURS),
            }
        )

    def get_session(self, session_id: str) -> Optional[dict]:
        doc_ref = self.db.collection(COLLECTION).document(session_id)
        snapshot = doc_ref.get()
        if not snapshot.exists:
            return None
        return snapshot.to_dict()

    def update_slides(self, session_id: str, slides: List[dict]) -> None:
        doc_ref = self.db.collection(COLLECTION).document(session_id)
        doc_ref.update({"slides": slides})
