from typing import List, Optional

from pydantic import BaseModel, Field


class Slide(BaseModel):
    index: int
    title: str
    content: str


class DeckRequest(BaseModel):
    business_description: str = Field(..., min_length=10)


class DeckResponse(BaseModel):
    session_id: str
    slides: List[Slide]


class SlideDraftUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
