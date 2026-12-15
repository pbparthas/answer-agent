"""Image, audio and video tools, plus grounded web search, using Gemini (free tier).

Every call tries the configured Gemini models in order and backs off on rate limits, because the
free tier has tight per-minute limits.
"""

import mimetypes
import os
import re
import time

from smolagents import tool

from agent import config

_client = None


def _gemini():
    global _client
    if _client is None:
        from google import genai

        if not config.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is not set")
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def gemini_generate(contents, use_search: bool = False) -> str:
    """Call Gemini with fallback across models and retries on rate limits. Returns text or an error string."""
    from google.genai import types

    cfg = types.GenerateContentConfig(temperature=0)
    if use_search:
        cfg = types.GenerateContentConfig(temperature=0, tools=[types.Tool(google_search=types.GoogleSearch())])
    last_error = ""
    for model in config.GEMINI_MODELS:
        for attempt in range(3):
            try:
                resp = _gemini().models.generate_content(model=model, contents=contents, config=cfg)
                text = resp.text or ""
                if use_search:
                    text += _sources(resp)
                return config.truncate(text) if text else f"Error: {model} returned no text"
            except Exception as exc:
                last_error = f"{model}: {type(exc).__name__}: {exc}"
                msg = str(exc).lower()
                if "perday" in msg.replace(" ", "") or "per day" in msg:
                    break  # daily free quota used up for this model: move on
                if "429" in msg or "resource_exhausted" in msg or "503" in msg or "overloaded" in msg:
                    time.sleep(8 * (attempt + 1))
                    continue
                break  # model not available or bad request: try the next model
    return f"Error: Gemini call failed ({last_error})"


def _sources(resp) -> str:
    try:
        chunks = resp.candidates[0].grounding_metadata.grounding_chunks or []
        urls = [f"- {c.web.title}: {c.web.uri}" for c in chunks if getattr(c, "web", None)]
        return "\n\nSources:\n" + "\n".join(urls) if urls else ""
    except Exception:
        return ""


def _file_part(path: str):
    from google.genai import types

    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) > 18 * 1024 * 1024:  # inline limit; upload bigger files
        return _gemini().files.upload(file=path)
    return types.Part.from_bytes(data=data, mime_type=mime)


@tool
def describe_image(image_path: str, question: str) -> str:
    """Look at an image (photo, chart, diagram, chess board, screenshot, table) and answer a question about it.
    Ask a specific question, e.g. 'List every number written in the image' or 'Give the chess position in FEN'.

    Args:
        image_path: Local path of the image file.
        question: What you need to know from the image. Be specific and ask for exact values.
    """
    if not os.path.exists(image_path):
        return f"Error: no file at {image_path}"
    prompt = question + "\nBe precise and literal. If something is unreadable, say so instead of guessing."
    return gemini_generate([_file_part(image_path), prompt])


@tool
def transcribe_audio(audio_path: str, instructions: str = "") -> str:
    """Transcribe an audio file (mp3, wav, m4a...) word for word. Optionally add instructions such as
    'also list the page numbers mentioned'.

    Args:
        audio_path: Local path of the audio file.
        instructions: Optional extra instructions about what to extract.
    """
    if not os.path.exists(audio_path):
        return f"Error: no file at {audio_path}"
    prompt = "Transcribe this audio verbatim."
    if instructions:
        prompt += " Then, separately: " + instructions
    return gemini_generate([_file_part(audio_path), prompt])


def _youtube_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


@tool
def youtube_transcript(url: str) -> str:
    """Get the spoken transcript (captions) of a YouTube video. Use this for questions about what is said.
    For what is shown on screen, use analyze_video.

    Args:
        url: The YouTube video URL.
    """
    vid = _youtube_id(url)
    if not vid:
        return f"Error: could not find a video id in {url}"
    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        fetched = YouTubeTranscriptApi().fetch(vid)
        lines = [f"[{int(s.start)}s] {s.text}" for s in fetched.snippets]
        return config.truncate("\n".join(lines))
    except Exception as exc:
        return (
            f"Error: no transcript available ({type(exc).__name__}). "
            "Try analyze_video with a question about what is said or shown."
        )


@tool
def analyze_video(url_or_path: str, question: str) -> str:
    """Watch a video (a YouTube URL or a local video file) and answer a question about what is shown or said.
    Ask for exact counts, names or quotes.

    Args:
        url_or_path: YouTube URL or local video file path.
        question: What you need to know from the video.
    """
    from google.genai import types

    if url_or_path.startswith("http"):
        part = types.Part(file_data=types.FileData(file_uri=url_or_path))
    elif os.path.exists(url_or_path):
        part = _file_part(url_or_path)
    else:
        return f"Error: no file or URL at {url_or_path}"
    prompt = question + "\nWatch the whole video. Be precise; give timestamps for what you report."
    return gemini_generate([part, prompt])


@tool
def google_search(query: str) -> str:
    """Search the web with Google (via Gemini grounding) and get a short answer with source URLs.
    Good for quick fact lookups; open the sources with visit_webpage to confirm exact details.

    Args:
        query: The search query or question.
    """
    prompt = (
        f"Search the web and answer factually: {query}\n"
        "Give the key facts and exact figures you found. If unsure, say so."
    )
    return gemini_generate([prompt], use_search=True)
