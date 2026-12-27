"""Streamlit interface for the YouTube AI Summarizer."""

from dotenv import load_dotenv
import os
import streamlit as st

from src.summarizer import answer_question, summarize_transcript, summarize_video_url
from src.transcript import TranscriptError, extract_video_id, get_transcript

load_dotenv()
try:
    cloud_secrets = st.secrets
    for secret_name in ("GOOGLE_API_KEY", "GEMINI_MODEL"):
        secret_value = cloud_secrets.get(secret_name)
        if secret_value and not os.getenv(secret_name):
            os.environ[secret_name] = str(secret_value)
except st.errors.StreamlitSecretNotFoundError:
    pass

st.set_page_config(page_title="YouTube AI Summarizer", page_icon="▶️", layout="centered")
st.title("YouTube AI Summarizer")
st.write("Summarize a YouTube video in the language you prefer.")

LANGUAGE_CHOICES = {
    "English": "English",
    "తెలుగు — Telugu": "Telugu",
    "हिन्दी — Hindi": "Hindi",
    "தமிழ் — Tamil": "Tamil",
    "ಕನ್ನಡ — Kannada": "Kannada",
    "മലയാളം — Malayalam": "Malayalam",
    "বাংলা — Bengali": "Bengali",
    "मराठी — Marathi": "Marathi",
    "ગુજરાતી — Gujarati": "Gujarati",
    "ਪੰਜਾਬੀ — Punjabi": "Punjabi",
    "ଓଡ଼ିଆ — Odia": "Odia",
    "অসমীয়া — Assamese": "Assamese",
    "සිංහල — Sinhala": "Sinhala",
    "اردو — Urdu": "Urdu",
    "العربية — Arabic": "Arabic",
    "فارسی — Persian": "Persian",
    "中文（简体）— Chinese (Simplified)": "Simplified Chinese",
    "中文（繁體）— Chinese (Traditional)": "Traditional Chinese",
    "日本語 — Japanese": "Japanese",
    "한국어 — Korean": "Korean",
    "Español — Spanish": "Spanish",
    "Português — Portuguese": "Portuguese",
    "Français — French": "French",
    "Deutsch — German": "German",
    "Italiano — Italian": "Italian",
    "Русский — Russian": "Russian",
    "Українська — Ukrainian": "Ukrainian",
    "Türkçe — Turkish": "Turkish",
    "Tiếng Việt — Vietnamese": "Vietnamese",
    "ไทย — Thai": "Thai",
    "Bahasa Indonesia — Indonesian": "Indonesian",
    "Bahasa Melayu — Malay": "Malay",
    "Filipino": "Filipino",
    "Kiswahili — Swahili": "Swahili",
    "Nederlands — Dutch": "Dutch",
    "Polski — Polish": "Polish",
    "Ελληνικά — Greek": "Greek",
    "עברית — Hebrew": "Hebrew",
    "नेपाली — Nepali": "Nepali",
    "Other (type a language)": "Other",
}
LANGUAGE_CODES = {
    "Telugu": ("te", "en"), "Hindi": ("hi", "en"), "Tamil": ("ta", "en"),
    "Kannada": ("kn", "en"), "Malayalam": ("ml", "en"), "Bengali": ("bn", "en"),
    "Marathi": ("mr", "en"), "Gujarati": ("gu", "en"), "Punjabi": ("pa", "en"),
    "Odia": ("or", "en"), "Assamese": ("as", "en"), "Sinhala": ("si", "en"),
    "Urdu": ("ur", "en"), "Arabic": ("ar", "en"), "Persian": ("fa", "en"),
    "Simplified Chinese": ("zh-Hans", "zh", "en"), "Traditional Chinese": ("zh-Hant", "zh", "en"),
    "Japanese": ("ja", "en"), "Korean": ("ko", "en"), "Spanish": ("es", "en"),
    "Portuguese": ("pt", "en"), "French": ("fr", "en"), "German": ("de", "en"),
    "Italian": ("it", "en"), "Russian": ("ru", "en"), "Ukrainian": ("uk", "en"),
    "Turkish": ("tr", "en"), "Vietnamese": ("vi", "en"), "Thai": ("th", "en"),
    "Indonesian": ("id", "en"), "Malay": ("ms", "en"), "Filipino": ("fil", "en"),
    "Swahili": ("sw", "en"), "Dutch": ("nl", "en"), "Polish": ("pl", "en"),
    "Greek": ("el", "en"), "Hebrew": ("he", "en"), "Nepali": ("ne", "en"),
}

url = st.text_input("YouTube video URL", placeholder="https://www.youtube.com/watch?v=...")
language_label = st.selectbox("Summary language", list(LANGUAGE_CHOICES))
summary_language = LANGUAGE_CHOICES[language_label]
if summary_language == "Other":
    summary_language = st.text_input("Enter a language", placeholder="For example, Yoruba")
submitted = st.button("Summarize video", type="primary")

if submitted:
    st.session_state.pop("video_summary_result", None)
    st.session_state.pop("video_chat_messages", None)
    try:
        if not summary_language.strip():
            raise ValueError("Enter the language you want the summary written in.")
        video_id = extract_video_id(url)
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        with st.spinner("Retrieving transcript…"):
            preferred_languages = LANGUAGE_CODES.get(summary_language, ("en",))
            try:
                transcript = get_transcript(video_id, languages=preferred_languages)
            except TranscriptError:
                transcript = None
        if transcript:
            st.success(f"Transcript retrieved ({len(transcript):,} characters).")
            with st.spinner("Asking Gemini to summarize…"):
                summary = summarize_transcript(transcript, output_language=summary_language)
        else:
            st.info("Captions could not be fetched here. Gemini will summarize the public video directly.")
            with st.spinner("Asking Gemini to inspect the video…"):
                summary = summarize_video_url(video_url, output_language=summary_language)
        st.session_state.video_summary_result = {
            "video_id": video_id,
            "video_url": video_url,
            "summary": summary.model_dump(),
            "language": summary_language,
        }
        st.session_state.video_chat_messages = []
    except ValueError as exc:
        st.error(str(exc))
    except TranscriptError as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Summarization failed: {exc}")

result = st.session_state.get("video_summary_result")
if result:
    summary = result["summary"]
    st.subheader("Concise summary")
    st.write(summary["concise_summary"])
    st.subheader("Detailed summary")
    st.write(summary["detailed_summary"])
    st.subheader("Key takeaways")
    for takeaway in summary["key_takeaways"]:
        st.markdown(f"- {takeaway}")

    download_text = (
        f"# YouTube video summary\n\n## Concise summary\n{summary['concise_summary']}\n\n"
        f"## Detailed summary\n{summary['detailed_summary']}\n\n## Key takeaways\n"
        + "\n".join(f"- {item}" for item in summary["key_takeaways"])
    )
    st.download_button(
        "Download summary", download_text,
        file_name=f"{result['video_id']}-summary.md", mime="text/markdown",
    )

    st.divider()
    st.subheader("Chat with this video")
    st.caption("Video questions use the video's speech and visuals; unrelated questions use general knowledge.")
    messages = st.session_state.setdefault("video_chat_messages", [])
    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask a question about the video")
    if question:
        messages.append({"role": "user", "content": question})
        try:
            with st.spinner("Checking the video transcript…"):
                answer = answer_question(
                    result["video_url"],
                    question,
                    history=messages[:-1],
                    output_language=result["language"],
                )
            messages.append({"role": "assistant", "content": answer})
        except Exception as exc:
            messages.append({"role": "assistant", "content": f"I couldn't answer that: {exc}"})
        st.rerun()

with st.expander("How it works"):
    st.markdown(
        "1. The app validates the video URL and extracts its ID.\n"
        "2. The app uses captions in your selected language when available, then falls back to another available caption language.\n"
        "3. LangChain asks Gemini to write the summary in your selected language.\n"
        "4. The chat uses the video for video questions and general knowledge for unrelated questions.\n"
        "5. Pydantic validates the structured result before it is displayed."
    )
