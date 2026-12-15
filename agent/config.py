"""Settings, read from environment variables so models can be swapped without code changes."""

import os

SCORING_API = os.getenv("SCORING_API", "https://agents-course-unit4-scoring.hf.space")

# Models (LiteLLM ids). Manager reasons and answers; researcher reads the web cheaply.
MANAGER_MODEL = os.getenv("MANAGER_MODEL", "anthropic/claude-sonnet-5-5")
RESEARCHER_MODEL = os.getenv("RESEARCHER_MODEL", "anthropic/claude-haiku-5-5")

# Gemini (google-genai SDK) for images, audio, video and grounded search.
# Free tier only: on a rate limit or an unavailable model we try the next one.
GEMINI_MODELS = [
    m.strip()
    for m in os.getenv("GEMINI_MODELS", "gemini-3.8-flash,gemini-3.5-flash,gemini-3.5-flash-lite").split(",")
    if m.strip()
]

# Limits that stop a confused run from looping and spending.
MANAGER_MAX_STEPS = int(os.getenv("MANAGER_MAX_STEPS", "14"))
RESEARCHER_MAX_STEPS = int(os.getenv("RESEARCHER_MAX_STEPS", "8"))
PLANNING_INTERVAL = int(os.getenv("PLANNING_INTERVAL", "4"))
TOOL_TIMEOUT = int(os.getenv("TOOL_TIMEOUT", "30"))
MAX_TOOL_CHARS = int(os.getenv("MAX_TOOL_CHARS", "20000"))

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")


def truncate(text: str, limit: int = MAX_TOOL_CHARS) -> str:
    """Keep tool output inside the context budget, and say so when cut."""
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n\n[... truncated {len(text) - limit} characters ...]"
