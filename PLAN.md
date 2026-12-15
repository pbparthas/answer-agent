# answer-agent — GAIA agent plan (HF Agents Course, Unit 4)

Goal: an agent that answers the 20 GAIA level-1 questions from the course scoring API on its own and scores **70%+** (pass mark 30%). It's built only for this benchmark, but every question is worked out from scratch each run: no hard-coded answers, no per-task rules, no use of the public GAIA answer key.

## Model stack
| Role | Model | Why |
|---|---|---|
| Manager (plans, writes code, gives the final answer) | Claude Sonnet 5.5 | Strong reasoning |
| Web researcher (managed agent: search, read pages, Wikipedia) | Claude Haiku 5.5 | Cheap for routine reading |
| Vision, audio, video, grounded search | Gemini Flash (free tier) | Native multimodal, free |

All three are called through LiteLLM (smolagents `LiteLLMModel`), so moving a role to another model is a one-line config change.

## Architecture (smolagents)
```
run.py            fetch questions → run agent → save run log → (optional) submit
.github/workflows/ debug.yml (no submit) and submit.yml
agent/
  config.py       model ids, step limits, cost guards (from env)
  manager.py      CodeAgent (Sonnet) + managed web_researcher (Haiku) + tools
  prompts.py      GAIA answer rules (short, exact, no units unless asked, no "FINAL ANSWER")
  tools/
    files.py      download task file (GET /files/{task_id}); read Excel/CSV, PDF, text/code, zip
    vision.py     ask a question about an image (Gemini)
    audio.py      transcribe audio (Gemini)
    video.py      YouTube: transcript first, Gemini video understanding as fallback
    search.py     DuckDuckGo + visit page + Wikipedia; Gemini grounded search as fallback
  answer.py       final clean-up (strip prefixes, trailing full stops, number formats)
evals/
  run_local.py    run all or chosen questions, save answers + traces to runs/<timestamp>.json
  failures.md     failure log: question type → failure category → fix → result
```

## Where it runs (no HF Space)
HF now charges for Gradio/Docker Spaces on CPU Basic (only Static is free), so the agent runs on **GitHub Actions** instead, which is free for public repos:
- `debug` workflow: runs chosen or all questions, does **not** submit, uploads the run log (answers + traces) as an artifact.
- `submit` workflow: full run, then POST /submit with your HF username and `agent_code` = this public GitHub repo URL.
- You trigger both from your phone: GitHub → Actions → Run workflow.
- The certificate app (agents-course/Unit4-Final-Certificate) only checks the score row for your HF username in `agents-course/unit4-students-scores` (≥30). It doesn't check that the code link is a Space. You claim the certificate on that page after logging in with HF.

Guards: `max_steps` on every agent, a final-answer check (non-empty, short, no explanations), timeouts and clear error strings in every tool (errors are observations), spend limits set in the Anthropic console and Google Cloud billing.

## Secrets (never in code or chat)
- GitHub repo → Settings → Secrets and variables → Actions: `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`
- Variable (not secret): `HF_USERNAME`
- The repo is public (the course asks for a public code link), so `.env` stays git-ignored.

## Phases
0. **Setup**: get API keys and add them as GitHub Actions secrets; set HF_USERNAME.
1. **Skeleton**: run.py with the API flow, the two workflows + manager agent + search tools; a smoke run on 3 questions.
2. **Files**: Excel/CSV, PDF, text/code, zip readers.
3. **Multimodal**: image, audio, YouTube.
4. **First full run**: score + failure log. Categories: missing tool, wrong tool use, retrieval miss, reasoning error, formatting/exact-match, timeout/limit.
5. **Tuning rounds**: fix by category, re-run, track the score per round. Stop at 70%+ or when gains flatten.
6. **Submit and claim** the Certificate of Completion.

## Cost (estimates)
- About $1–2 per 20-question run on the mixed stack (Haiku $0.10/$0.50, Sonnet $2/$10 per 1M tokens; prompt caching cuts the resent history).
- About $10–20 total with ~10 tuning runs. Build and debug on single questions; save full runs for scoring.

## Rules
- The agent answers. Claude Code builds and debugs the agent and reads traces to find *why* it failed; it never solves the questions or looks up the answer key.
- Partha owns the failure analysis and must be able to explain each fix.
