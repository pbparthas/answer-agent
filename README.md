# answer-agent

A GAIA agent for the Hugging Face Agents Course final assignment (Unit 4). It answers the 20 level-1 GAIA questions from the course scoring API by itself.

- **Manager:** Claude Sonnet 5.5 (smolagents CodeAgent): plans, writes Python, answers
- **Web researcher:** Claude Haiku 5.5 (managed ToolCallingAgent): search, pages, Wikipedia
- **Media:** Gemini (free tier): images, audio, YouTube, Google-grounded search
- **Files:** Excel/CSV, PDF, Word, PowerPoint, text/code, zip

Runs on GitHub Actions (HF Gradio Spaces now need a paid plan):
- **Actions → debug → Run workflow**: run N questions or chosen task ids, no submit; the run log (answers + traces) is attached as an artifact.
- **Actions → submit → Run workflow** (type `SUBMIT`): run all questions and submit; the score is in the job summary.

Secrets (Settings → Secrets and variables → Actions): `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`; variable `HF_USERNAME`.

See [PLAN.md](PLAN.md) for the design and [evals/failures.md](evals/failures.md) for the failure log.
