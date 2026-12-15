"""Web tools that work from GitHub Actions runners.

- web_search: Claude's server-side web search (via LiteLLM), because DuckDuckGo returns nothing from
  shared cloud IPs. Costs $10 per 1,000 searches plus tokens.
- visit_webpage: fetches pages with a proper User-Agent (Wikipedia refuses anonymous clients).
"""

import re

import requests
from smolagents import tool

from agent import config

USER_AGENT = "answer-agent/1.0 (https://github.com/pbparthas/answer-agent; HF Agents Course GAIA project)"
HEADERS = {"User-Agent": USER_AGENT, "Accept-Language": "en"}


@tool
def web_search(query: str) -> str:
    """Search the web and return what the top results say, with their URLs. Use focused queries.
    Open promising URLs with visit_webpage to read the exact details.

    Args:
        query: The search query.
    """
    import litellm

    try:
        resp = litellm.completion(
            model=config.RESEARCHER_MODEL,
            api_key=config.ANTHROPIC_API_KEY or None,
            web_search_options={"search_context_size": "low"},
            messages=[{
                "role": "user",
                "content": (
                    f"Search the web for: {query}\n"
                    "Report what the most relevant results say, with exact figures and names, and list each "
                    "result's URL. Do not answer from memory; only report what the search returned."
                ),
            }],
            max_tokens=1500,
        )
        return config.truncate(resp.choices[0].message.content or "Error: empty search result")
    except Exception as exc:
        return f"Error: web search failed ({type(exc).__name__}: {exc})"


@tool
def visit_webpage(url: str) -> str:
    """Fetch a web page and return its content as markdown text. Works for Wikipedia (including old
    revisions via 'oldid' URLs), news sites, docs and most public pages.

    Args:
        url: Full URL of the page to read.
    """
    try:
        from markdownify import markdownify

        resp = requests.get(url, headers=HEADERS, timeout=config.TOOL_TIMEOUT)
        resp.raise_for_status()
        ctype = resp.headers.get("content-type", "")
        if "html" not in ctype:
            return config.truncate(resp.text)
        text = markdownify(resp.text, heading_style="ATX")
        text = re.sub(r"\n{3,}", "\n\n", text)
        return config.truncate(text, limit=40000)
    except Exception as exc:
        return f"Error fetching {url}: {type(exc).__name__}: {exc}"
