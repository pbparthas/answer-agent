# Failure log

One row per failed question per run. Categories: missing tool, wrong tool use, retrieval miss, reasoning error, formatting/exact-match, timeout/limit, infrastructure.

| Run | Task (first 8) | Question type | Category | What went wrong (from the trace) | Fix | Result next run |
|---|---|---|---|---|---|---|
| smoke-1 (3 Qs) | all | any | infrastructure | Claude Sonnet 5.5 rejected `temperature=0` (only the default is allowed) | Don't set temperature for Claude models | Fixed |
| smoke-2 (3 Qs) | all web | web lookup | infrastructure | Wikipedia returned 403 to every page fetch (anonymous client blocked) | visit_webpage + Wikipedia tool send an identifying User-Agent | Fixed in smoke-3 |
| smoke-2 | all web | web lookup | infrastructure | DuckDuckGo returned "No results" from GitHub runner IPs | Search through Claude's server-side web search | Fixed in smoke-3 |
| smoke-2 | video Q | video | infrastructure | Gemini free-tier 429 on grounded search; retries wasted ~3 min | Gemini used for media only; skip a model on daily-quota errors | Fixed in smoke-3 |
| smoke-2 | video Q | video | infrastructure | YouTube blocks transcript download from cloud IPs | Agent falls back to Gemini watching the video (works) | Expected |
| full-1 (20 Qs) | 5 tasks with files | image, audio, code, Excel | infrastructure | Course API `/files/{task_id}` returned 404 "No file path associated" for every attachment (known server-side bug) | Fallback: fetch only the attachment by exact file name from the gated GAIA dataset (needs HF_TOKEN); metadata/answers never read | Pending HF_TOKEN |
| full-1 | 2 tasks | missing file | integrity | With no file, the agent called the scoring API and the gated GAIA dataset itself, and once answered "from recollection of the GAIA task" | Prompt integrity rules: no benchmark recall, no scoring API/dataset access; the agent is told when an attachment is missing | Next run |
| full-1 | 1 task | audio | infrastructure | RecursionError in smolagents' trace serialiser after max steps | Raised the recursion limit; error still recorded, not fatal | Next run |
| full-1 | several | any | tool use | `open()` is blocked in the code sandbox; the agent tried to save files | Expected sandbox rule; attachments arrive pre-downloaded | n/a |
| full-2 (20 Qs) | 5 file tasks | files | infrastructure | GAIA dataset returned 403 (access not yet granted to the token's account) | Partha accepted the dataset terms / fixed token | Fixed in files-1 |
| full-2 | 5 file tasks | files | integrity | (check) With files missing, the agent stated the file was unavailable in 3-4 steps; no API/dataset access, no recall | Integrity rules working | OK |
| files-1 (5 Qs) | all 5 | files | infrastructure | All 5 attachments downloaded from the GAIA dataset; every file question produced an answer | n/a | OK |
| files-1 | image Q | image | tool use / format | 6 code-parsing errors across runs: Sonnet sometimes writes tool-call markup (`<invoke><parameter name="code">`) instead of `<code>` tags, wasting steps | Lenient parser extracts the code from that markup | Next run |
| files-1 | image Q | image | infrastructure | Gemini free-tier rate limits made two image steps take ~4 min each | Accepted (free tier); no change | n/a |
| submit-1 (20 Qs) | 19 of 20 | all | infrastructure | Anthropic API returned "You have reached your specified API usage limits" from question 2 on; empty answers were still submitted → score 5% (1/20) | run.py now stops on a spend-limit error and refuses to submit if any question errored | Raise the limit, then resubmit |

## Score history
| Run | Date | Score | Notes |
|---|---|---|---|
| submit-1 | 2026-12-15 | 5% (1/20) | Anthropic spend limit hit after Q1; empty answers submitted (guard added) |
| submit-2 | 2026-12-15 | **95% (19/20)** | All 20 answered, no errors; manager ~1.04M input / 67k output tokens |
