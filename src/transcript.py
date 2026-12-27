"""YouTube URL validation and transcript retrieval."""

import re
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled, VideoUnavailable

VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")


class TranscriptError(Exception):
    """A user-facing transcript retrieval error."""


def extract_video_id(url: str) -> str:
    """Return a validated 11-character ID from common YouTube URL forms."""
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    video_id = ""
    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        else:
            parts = parsed.path.strip("/").split("/")
            if len(parts) >= 2 and parts[0] in {"embed", "shorts", "live"}:
                video_id = parts[1]
    if not VIDEO_ID_PATTERN.fullmatch(video_id):
        raise ValueError("Enter a valid YouTube video URL (watch, youtu.be, Shorts, or live).")
    return video_id


def get_transcript(video_id: str, languages: tuple[str, ...] = ("en", "te")) -> str:
    """Fetch preferred captions, falling back to any caption language on the video."""
    try:
        transcript_list = YouTubeTranscriptApi().list(video_id)
        try:
            transcript = transcript_list.find_manually_created_transcript(list(languages))
        except NoTranscriptFound:
            try:
                transcript = transcript_list.find_generated_transcript(list(languages))
            except NoTranscriptFound:
                # The summary can be translated even when captions aren't in the
                # requested language, so use any caption YouTube makes available.
                transcript = next(iter(transcript_list), None)
                if transcript is None:
                    raise TranscriptError("YouTube reports no captions for this video.")
        snippets = transcript.fetch()
        text = " ".join(item.text.strip() for item in snippets if item.text.strip())
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            raise TranscriptError("The transcript was empty.")
        return text
    except (TranscriptsDisabled, NoTranscriptFound) as exc:
        raise TranscriptError("Captions are disabled or unavailable for this video.") from exc
    except VideoUnavailable as exc:
        raise TranscriptError("YouTube could not access this video. Check that it is public and available.") from exc
    except TranscriptError:
        raise
    except Exception as exc:
        raise TranscriptError(f"Could not retrieve the transcript: {exc}") from exc
