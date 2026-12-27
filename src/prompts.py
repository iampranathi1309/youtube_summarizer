"""Prompt templates for transcript summarization."""

MAP_PROMPT = """Extract the main claims, explanations, examples, and conclusions from this transcript segment.
Keep the notes faithful to the segment and compact. Do not invent facts.

Transcript segment:
{transcript}
"""

FINAL_PROMPT = """Create a useful video summary from these transcript notes.
Return a concise summary, a detailed summary, and 4-8 key takeaways.
Use only information in the notes. If details are unclear, do not guess.
Write the complete response in {output_language}.

Transcript notes:
{notes}
"""

