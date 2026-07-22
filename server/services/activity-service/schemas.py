from typing import Literal
from pydantic import BaseModel, Field


class ActivitySearchRequest(BaseModel):
    destination: str


class ActivitySearchResponse(BaseModel):
    text: str = Field(description="Concatenated destination-filtered search snippets.")
    filtered_hits: int = Field(description="Count of results that mentioned the destination.")
    signal: Literal["strong", "weak"] = Field(
        description="strong if enough destination-relevant hits; weak otherwise."
    )
