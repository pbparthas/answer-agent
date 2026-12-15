"""Fetch the GAIA questions, run the agent on each, save a run log, and optionally submit.

Examples:
  python run.py --limit 3              # first 3 questions, no submit
  python run.py --tasks <id1>,<id2>    # chosen questions, no submit
  python run.py --submit               # all questions, then submit for scoring
"""

import argparse
import datetime as dt
import json
import os
import sys
import time
import traceback

import requests

sys.setrecursionlimit(20000)  # smolagents' trace serialiser recursed past the default once

from agent import config

FILES_DIR = "task_files"


def get_questions() -> list[dict]:
    for attempt in range(5):
        try:
            resp = requests.get(f"{config.SCORING_API}/questions", timeout=60)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            print(f"Fetching questions failed ({exc}); retrying...", flush=True)
            time.sleep(10 * (attempt + 1))
    sys.exit("Could not fetch questions from the scoring API.")


def download_file(task: dict) -> str | None:
    name = task.get("file_name") or ""
    if not name:
        return None
    os.makedirs(FILES_DIR, exist_ok=True)
    path = os.path.join(FILES_DIR, f"{task['task_id']}_{os.path.basename(name)}")
    if os.path.exists(path):
        return path
    try:
        resp = requests.get(f"{config.SCORING_API}/files/{task['task_id']}", timeout=120)
        resp.raise_for_status()
        with open(path, "wb") as fh:
            fh.write(resp.content)
        return path
    except Exception as exc:
        print(f"  course API has no file for {task['task_id']} ({exc}); trying the GAIA dataset", flush=True)
    return download_from_gaia(name, path)


def download_from_gaia(file_name: str, path: str) -> str | None:
    """Fallback for a known course-API bug (/files returns 404 for every attachment).

    Fetches ONLY the attachment itself, by its exact file name, from the official gated GAIA dataset
    (validation split). It never reads the dataset's metadata, which holds the answers.
    Needs HF_TOKEN from an account that has accepted the GAIA dataset terms.
    """
    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        print("  HF_TOKEN not set; cannot fetch the attachment", flush=True)
        return None
    try:
        import shutil

        from huggingface_hub import hf_hub_download

        cached = hf_hub_download(
            repo_id="gaia-benchmark/GAIA", repo_type="dataset",
            filename=f"2023/validation/{os.path.basename(file_name)}", token=token,
        )
        shutil.copy(cached, path)
        return path
    except Exception as exc:
        print(f"  GAIA attachment download failed: {type(exc).__name__}: {exc}", flush=True)
        return None


def submit(answers: list[dict]) -> dict:
    username = os.getenv("HF_USERNAME", "").strip()
    repo = os.getenv("GITHUB_REPOSITORY", "pbparthas/answer-agent")
    if not username:
        sys.exit("HF_USERNAME is not set; cannot submit.")
    payload = {
        "username": username,
        "agent_code": f"https://github.com/{repo}/tree/main",
        "answers": [{"task_id": a["task_id"], "submitted_answer": a["submitted_answer"]} for a in answers],
    }
    resp = requests.post(f"{config.SCORING_API}/submit", json=payload, timeout=120)
    try:
        body = resp.json()
    except Exception:
        body = {"status_code": resp.status_code, "text": resp.text[:1000]}
    return body


def write_summary(lines: list[str]) -> None:
    text = "\n".join(lines)
    print(text)
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", default="", help="comma-separated task ids to run")
    parser.add_argument("--limit", type=int, default=0, help="run only the first N questions")
    parser.add_argument("--submit", action="store_true", help="submit answers for scoring")
    args = parser.parse_args()

    from agent.manager import solve  # imported late so --help works without keys

    questions = get_questions()
    if args.tasks:
        wanted = {t.strip() for t in args.tasks.split(",") if t.strip()}
        questions = [q for q in questions if q["task_id"] in wanted]
    if args.limit:
        questions = questions[: args.limit]
    if args.submit and (args.tasks or args.limit):
        sys.exit("Submit runs must cover all questions (no --tasks/--limit).")

    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    os.makedirs("runs", exist_ok=True)
    log = {"run_id": run_id, "models": {"manager": config.MANAGER_MODEL, "researcher": config.RESEARCHER_MODEL,
                                         "gemini": config.GEMINI_MODELS}, "results": []}
    answers = []
    for i, task in enumerate(questions, 1):
        print(f"\n=== [{i}/{len(questions)}] {task['task_id']} ===", flush=True)
        file_path = download_file(task)
        if task.get("file_name") and not file_path:
            print("  !! attachment missing; the agent will be told so", flush=True)
        record = {"task_id": task["task_id"], "level": task.get("Level"), "question": task["question"],
                  "file": file_path}
        try:
            record.update(solve(task["question"], file_path, missing_file=bool(task.get("file_name")) and not file_path))
        except Exception as exc:
            record.update({"answer": "", "state": "error", "error": f"{type(exc).__name__}: {exc}",
                           "traceback": traceback.format_exc()[-3000:]})
            print(f"  !! {record['error']}\n{record['traceback']}", flush=True)
            if "usage limit" in str(exc).lower() or "credit balance" in str(exc).lower():
                log["aborted"] = "API spend limit reached"
                print("  !! API spend limit reached: stopping the run", flush=True)
                log["results"].append(record)
                break
        print(f"  -> answer: {record.get('answer')!r} ({record.get('state')}, {record.get('steps')} steps)", flush=True)
        log["results"].append(record)
        answers.append({"task_id": task["task_id"], "submitted_answer": record.get("answer", "")})
        with open(f"runs/run-{run_id}.json", "w", encoding="utf-8") as fh:
            json.dump(log, fh, indent=2, default=str)

    in_tok = sum(r.get("input_tokens") or 0 for r in log["results"])
    out_tok = sum(r.get("output_tokens") or 0 for r in log["results"])
    lines = [f"## Run {run_id}", "", "| # | task | file | steps | state | answer |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(log["results"], 1):
        ans = str(r.get("answer", "")).replace("|", "\\|")[:80]
        lines.append(f"| {i} | {r['task_id'][:8]} | {'yes' if r.get('file') else ''} | {r.get('steps', '')} | {r.get('state')} | {ans} |")
    lines += ["", f"Manager-reported tokens: {in_tok} in / {out_tok} out (researcher calls are not all counted here)."]

    errors = [r["task_id"] for r in log["results"] if r.get("state") == "error"]
    if args.submit and (errors or log.get("aborted") or len(log["results"]) < len(questions)):
        lines += ["", f"## Not submitted", f"{len(errors)} question(s) errored or the run stopped early "
                  f"({log.get('aborted', 'errors')}). Fix that and run again; nothing was sent for scoring."]
        write_summary(lines)
        sys.exit(1)
    if args.submit:
        result = submit(answers)
        log["submission"] = result
        with open(f"runs/run-{run_id}.json", "w", encoding="utf-8") as fh:
            json.dump(log, fh, indent=2, default=str)
        lines += ["", "## Submission", "```", json.dumps(result, indent=2), "```"]
    write_summary(lines)


if __name__ == "__main__":
    main()
