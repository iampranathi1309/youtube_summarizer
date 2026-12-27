"""Gemini map-reduce summarization with structured Pydantic output."""

import os
import re
import time

from google import genai
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from src.prompts import FINAL_PROMPT, MAP_PROMPT
from src.schemas import VideoSummary

CHUNK_SIZE = 12_000
INTERACTION_TIMEOUT_SECONDS = 180
INTERACTION_POLL_SECONDS = 3


class SegmentNotes(BaseModel):
    notes: str = Field(description="Faithful compact notes for this transcript segment.")


def _run_video_interaction(client, model_name: str, prompt: str, video_url: str) -> str:
    """Run Gemini video analysis as a background task with a bounded wait."""
    interaction = client.interactions.create(
        model=model_name,
        input=[
            {"type": "text", "text": prompt},
            {"type": "video", "uri": video_url, "processing": "auto"},
        ],
        background=True,
    )

    deadline = time.monotonic() + INTERACTION_TIMEOUT_SECONDS
    while interaction.status in {"queued", "in_progress"}:
        if time.monotonic() >= deadline:
            raise TimeoutError(
                "Gemini is still processing this video. Try again later or use a video with captions."
            )
        time.sleep(INTERACTION_POLL_SECONDS)
        interaction = client.interactions.get(id=interaction.id)

    if interaction.status != "completed":
        details = getattr(interaction, "error", None)
        message = str(details) if details else f"Gemini interaction ended with status '{interaction.status}'."
        raise RuntimeError(message)

    return (interaction.output_text or "").strip()


def split_transcript(text: str, max_chars: int = CHUNK_SIZE) -> list[str]:
    """Split on whitespace into bounded chunks without dropping transcript text."""
    words = text.split()
    if not words:
        raise ValueError("Transcript is empty.")
    chunks: list[str] = []
    current: list[str] = []
    current_size = 0
    for word in words:
        if len(word) > max_chars:
            if current:
                chunks.append(" ".join(current))
                current, current_size = [], 0
            chunks.append(word)
        elif current and current_size + len(word) + 1 > max_chars:
            chunks.append(" ".join(current))
            current, current_size = [word], len(word)
        else:
            current.append(word)
            current_size += len(word) + (1 if len(current) > 1 else 0)
    if current:
        chunks.append(" ".join(current))
    return chunks


def summarize_transcript(
    transcript: str,
    api_key: str | None = None,
    output_language: str = "English",
) -> VideoSummary:
    """Summarize the full transcript, mapping long input before reducing notes."""
    key = api_key or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise ValueError("GOOGLE_API_KEY is missing. Add it to your .env file and restart the app.")
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    llm = ChatGoogleGenerativeAI(model=model_name, google_api_key=key, temperature=0.2)
    chunks = split_transcript(transcript)
    map_chain = ChatPromptTemplate.from_template(MAP_PROMPT) | llm.with_structured_output(SegmentNotes)
    notes = "\n\n".join(
        map_chain.invoke({"transcript": chunk}).notes for chunk in chunks
    ) if len(chunks) > 1 else chunks[0]

    # Reduce oversized map output in passes so the final call stays bounded too.
    while len(notes) > CHUNK_SIZE:
        note_chunks = split_transcript(notes)
        reduced_notes = "\n\n".join(
            map_chain.invoke({"transcript": chunk}).notes for chunk in note_chunks
        )
        if len(reduced_notes) >= len(notes):
            raise RuntimeError("Gemini did not compact the transcript notes enough for the final summary.")
        notes = reduced_notes
    final_chain = ChatPromptTemplate.from_template(FINAL_PROMPT) | llm.with_structured_output(VideoSummary)
    return final_chain.invoke({"notes": notes, "output_language": output_language})


def summarize_video_url(
    video_url: str,
    output_language: str = "English",
    api_key: str | None = None,
) -> VideoSummary:
    """Summarize a public YouTube video directly when captions are unavailable."""
    key = api_key or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise ValueError("GOOGLE_API_KEY is missing. Add it to your app secrets and restart the app.")
    if not video_url.strip():
        raise ValueError("A YouTube video URL is required.")

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    prompt = f"""Summarize the attached public YouTube video using its spoken content and visible details.
Return only a JSON object with string fields concise_summary and detailed_summary, and a key_takeaways array of 4 to 8 short strings.
Use only information from the video. Write every field in {output_language}.
"""
    client = genai.Client(api_key=key)
    try:
        raw_result = _run_video_interaction(client, model_name, prompt, video_url)
    finally:
        client.close()

    raw_result = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_result, flags=re.IGNORECASE).strip()
    return VideoSummary.model_validate_json(raw_result)


def answer_question(
    video_url: str,
    question: str,
    history: list[dict[str, str]] | None = None,
    output_language: str = "English",
    api_key: str | None = None,
) -> str:
    """Answer questions from the public YouTube video's audio and visuals."""
    key = api_key or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise ValueError("GOOGLE_API_KEY is missing. Add it to your .env file and restart the app.")
    if not video_url.strip() or not question.strip():
        raise ValueError("A YouTube video URL and a question are both required.")
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    recent_history = (history or [])[-8:]
    history_text = "\n".join(
        f"{item.get('role', 'user').title()}: {item.get('content', '')}"
        for item in recent_history
        if item.get("content")
    ) or "No earlier conversation."
    prompt = f"""Answer the user's question.
For questions about the attached YouTube video, use its spoken content and visible details as the source. Do not guess details that the video does not state or show; say when they cannot be verified from the video.
For questions unrelated to the video, answer directly using general knowledge and do not force a connection to the video.
If it is ambiguous whether a question refers to the video, use the recent chat context to decide.
When answering about the video, mention an approximate timestamp when useful.
Write the answer in {output_language}.

Earlier chat:
{history_text}

Current question: {question}
"""
    client = genai.Client(api_key=key)
    try:
        answer = _run_video_interaction(client, model_name, prompt, video_url)
    finally:
        client.close()
    if not answer:
        raise RuntimeError("Gemini returned an empty answer for this video question.")
    return answer
