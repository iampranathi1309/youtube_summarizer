# YouTube AI Summarizer

A small Streamlit app that retrieves available captions for a YouTube video and uses Google Gemini through LangChain to create a concise summary, detailed summary, and key takeaways in the language you choose.

## Setup

Python 3.11 or newer is recommended.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a Google AI Studio API key and put it in the root `.env` file:

```dotenv
GOOGLE_API_KEY=your_key_here
# Optional; defaults to gemini-3.5-flash-lite
GEMINI_MODEL=gemini-3.5-flash-lite
```

Keep `.env` private. It is listed in `.gitignore`; do not paste the key into source code or commit it.

## Run

```powershell
streamlit run app.py
```

Paste a public YouTube URL and choose a summary language. The selector includes common languages and an option to enter another language by name. The app prefers captions in the selected language and falls back to any available captions; Gemini writes the summary in the selected output language. For chat, the app passes the public YouTube URL to Gemini video understanding so video questions can use both speech and visuals, not just captions. Unrelated questions are answered using general knowledge. For video questions, the chatbot should not guess details it cannot verify in the video.

Long transcripts are split at word boundaries. Each part is summarized, then the notes are combined into a Pydantic-validated result. No transcript text is deliberately discarded.

## Project files

- `src/transcript.py` validates common YouTube URL forms and fetches captions.
- `src/prompts.py` holds the map and final summary instructions.
- `src/schemas.py` defines the Pydantic result shape.
- `src/summarizer.py` runs Gemini through LangChain and handles transcript chunks.
- `app.py` provides the Streamlit interface, transcript chat, and Markdown download.

YouTube's unofficial transcript endpoint can block requests or have no captions for a video. A transcript being available in YouTube's player does not guarantee this library can retrieve it from every network.

## Deploy to Render

1. Push this repository to GitHub. Keep `.env` out of Git; it is ignored.
2. In the [Render Dashboard](https://dashboard.render.com/), choose **New** → **Blueprint** and connect this repository. Render reads `render.yaml` and creates the web service.
3. Set `GOOGLE_API_KEY` when Render prompts for the secret environment variable. You can leave `GEMINI_MODEL` at its configured default or change it in the service's environment settings.
4. Deploy. Render installs `requirements.txt` and starts Streamlit on the port supplied by Render.

The service uses Render's free plan as configured in `render.yaml`; you can change `plan` there if you want a paid instance. Free services may spin down after inactivity, so the first visit after a quiet period can take longer.

## Deploy to Streamlit Community Cloud

1. Push this repository to GitHub. Keep `.env` out of Git; it is ignored.
2. Create an app at [share.streamlit.io](https://share.streamlit.io/), select this repository, branch `main`, and entrypoint `app.py`.
3. In deployment **Advanced settings → Secrets**, add:

   ```toml
   GOOGLE_API_KEY = "your_key_here"
   GEMINI_MODEL = "gemini-3.5-flash-lite"
   ```

4. Choose Python 3.11, matching the local environment, then deploy.

The app reads the key from Streamlit secrets in the cloud and from `.env` locally. If the cloud host cannot retrieve captions, it tries Gemini's direct video input for the summary. Direct Gemini video analysis requires the YouTube video to be public.
