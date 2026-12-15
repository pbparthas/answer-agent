# Failure log

One row per failed question per run. Categories: missing tool, wrong tool use, retrieval miss, reasoning error, formatting/exact-match, timeout/limit, infrastructure.

| Run | Task (first 8) | Question type | Category | What went wrong (from the trace) | Fix | Result next run |
|---|---|---|---|---|---|---|
| smoke-1 (3 Qs) | all | any | infrastructure | Claude Sonnet 5.5 rejected `temperature=0` (only the default is allowed) | Don't set temperature for Claude models | Fixed |
| smoke-2 (3 Qs) | all web | web lookup | infrastructure | Wikipedia returned 403 to every page fetch (anonymous client blocked) | visit_webpage + Wikipedia tool send an identifying User-Agent | Fixed in smoke-3 |
| smoke-2 | all web | web lookup | infrastructure | DuckDuckGo returned "No results" from GitHub runner IPs | Search through Claude's server-side web search | Fixed in smoke-3 |
| smoke-2 | video Q | video | infrastructure | Gemini free-tier 429 on grounded search; retries wasted ~3 min | Gemini used for media only; skip a model on daily-quota errors | Fixed in smoke-3 |
| smoke-2 | video Q | video | infrastructure | YouTube blocks transcript download from cloud IPs | Agent falls back to Gemini watching the video (works) | Expected |
