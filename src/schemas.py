"""Validated data returned by the summarization model."""

from pydantic import BaseModel, Field


class VideoSummary(BaseModel):
    concise_summary: str = Field(description="A concise summary in a few sentences.")
    detailed_summary: str = Field(description="A coherent, detailed summary of the video.")
    key_takeaways: list[str] = Field(min_length=1, description="The most useful points from the video.")


