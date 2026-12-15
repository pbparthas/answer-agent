"""Builds the agent team: a Sonnet manager (CodeAgent) with a Haiku web researcher as a managed agent."""

from smolagents import CodeAgent, LiteLLMModel, ToolCallingAgent, WikipediaSearchTool

import html
import re

import smolagents.agents as _sa_agents
from smolagents.utils import parse_code_blobs as _parse_code_blobs

from agent import config
from agent.answer import answer_is_well_formed, clean_answer
from agent.prompts import MANAGER_INSTRUCTIONS, RESEARCHER_DESCRIPTION, RESEARCHER_INSTRUCTIONS
from agent.tools.files import excel_cell_details, inspect_file
from agent.tools.media import analyze_video, describe_image, transcribe_audio, youtube_transcript
from agent.tools.search import USER_AGENT, visit_webpage, web_search

_INVOKE_CODE = re.compile(r'<parameter name="code">(.*?)(?:</parameter>|$)', re.DOTALL)


def _parse_code_blobs_lenient(text: str, code_block_tags):
    """Also accept code the model wrapped in tool-call markup instead of <code> tags.

    Sonnet sometimes writes `<invoke name="python_interpreter"><parameter name="code">...` and the step
    is wasted on a parsing error. The code itself is fine, so pull it out and run it.
    """
    try:
        return _parse_code_blobs(text, code_block_tags)
    except ValueError:
        found = _INVOKE_CODE.findall(text)
        if found:
            return "\n\n".join(html.unescape(c).strip() for c in found)
        raise


_sa_agents.parse_code_blobs = _parse_code_blobs_lenient

AUTHORIZED_IMPORTS = [
    "pandas", "numpy", "openpyxl", "json", "csv", "io", "os", "pathlib", "zipfile",
    "fractions", "decimal", "calendar", "string", "bs4", "requests", "chess",
]

# Prompt caching: the agent resends its whole history every step, so cache the system prompt and the
# latest message. LiteLLM turns these into Anthropic cache_control breakpoints.
_CACHE_POINTS = [{"location": "message", "role": "system"}, {"location": "message", "index": -1}]


def _model(model_id: str) -> LiteLLMModel:
    kwargs = {}
    if model_id.startswith("anthropic/"):
        # Current Claude models accept only the default temperature (1), so none is set here.
        kwargs["cache_control_injection_points"] = _CACHE_POINTS
        kwargs["api_key"] = config.ANTHROPIC_API_KEY or None
    else:
        kwargs["temperature"] = 0
    return LiteLLMModel(model_id=model_id, **kwargs)


def _wikipedia() -> WikipediaSearchTool:
    return WikipediaSearchTool(user_agent=USER_AGENT)


def build_agent() -> CodeAgent:
    researcher = ToolCallingAgent(
        tools=[web_search, visit_webpage, _wikipedia()],
        model=_model(config.RESEARCHER_MODEL),
        max_steps=config.RESEARCHER_MAX_STEPS,
        name="web_researcher",
        description=RESEARCHER_DESCRIPTION,
        instructions=RESEARCHER_INSTRUCTIONS,
        provide_run_summary=False,
    )
    return CodeAgent(
        tools=[
            inspect_file, excel_cell_details,
            describe_image, transcribe_audio, youtube_transcript, analyze_video,
            web_search, visit_webpage, _wikipedia(),
        ],
        model=_model(config.MANAGER_MODEL),
        managed_agents=[researcher],
        instructions=MANAGER_INSTRUCTIONS,
        max_steps=config.MANAGER_MAX_STEPS,
        planning_interval=config.PLANNING_INTERVAL,
        additional_authorized_imports=AUTHORIZED_IMPORTS,
        final_answer_checks=[answer_is_well_formed],
        return_full_result=True,
        verbosity_level=1,
    )


def build_task(question: str, file_path: str | None, missing_file: bool = False) -> str:
    task = question.strip()
    if missing_file:
        task += "\n\nNote: the attachment this question mentions could not be downloaded. Do not search for it."
    if file_path:
        task += (
            f"\n\nAttached file (local path): {file_path}\n"
            "Inspect it with the right tool before answering."
        )
    return task


def solve(question: str, file_path: str | None = None, missing_file: bool = False) -> dict:
    """Run a fresh agent on one question. Returns the cleaned answer plus data for the run log."""
    agent = build_agent()  # fresh agent per question: no memory carried between questions
    result = agent.run(build_task(question, file_path, missing_file))
    usage = result.token_usage
    return {
        "raw_answer": None if result.output is None else str(result.output),
        "answer": clean_answer(result.output),
        "state": result.state,
        "steps": len(result.steps),
        "input_tokens": getattr(usage, "input_tokens", None),
        "output_tokens": getattr(usage, "output_tokens", None),
        "seconds": round(result.timing.duration or 0, 1),
        "trace": result.steps,
    }
