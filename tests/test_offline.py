"""Offline checks: answer clean-up, file tools, and one agent loop with a fake model (no API keys, no network)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agent.answer import answer_is_well_formed, clean_answer  # noqa: E402


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("FINAL ANSWER: 42", "42"),
        ("The answer is Paris.", "Paris"),
        ('"blue"', "blue"),
        ("1,234,567", "1234567"),
        ("12.0", "12"),
        ("3.75", "3.75"),
        ("apples,bananas ,  cherries", "apples, bananas, cherries"),
        ("U.S.", "U.S."),
        ("Right\nbecause the text says so", "Right"),
        (17, "17"),
    ],
)
def test_clean_answer(raw, expected):
    assert clean_answer(raw) == expected


def test_answer_check_rejects_empty_and_essays():
    assert answer_is_well_formed("42")
    with pytest.raises(ValueError):
        answer_is_well_formed("")
    with pytest.raises(ValueError):
        answer_is_well_formed("x" * 400)


def test_inspect_file_csv_and_missing(tmp_path):
    from agent.tools.files import inspect_file

    p = tmp_path / "data.csv"
    p.write_text("item,qty\napple,3\n")
    assert "apple,3" in inspect_file(str(p))
    assert inspect_file(str(tmp_path / "nope.csv")).startswith("Error")


def test_inspect_file_excel(tmp_path):
    import pandas as pd

    from agent.tools.files import excel_cell_details, inspect_file

    p = tmp_path / "sales.xlsx"
    pd.DataFrame({"city": ["A", "B"], "sales": [10, 20]}).to_excel(p, index=False)
    out = inspect_file(str(p))
    assert "Sheet" in out and "B,20" in out
    assert '"cell": "A1"' in excel_cell_details(str(p))


def test_agent_loop_with_fake_model(monkeypatch):
    """The manager runs code, reads the observation and returns a cleaned final answer."""
    from smolagents.models import ChatMessage, MessageRole

    from agent import manager

    replies = iter([
        "Thought: compute it.\n<code>\nx = 6 * 7\nprint(x)\n</code>",
        "Thought: done.\n<code>\nfinal_answer('FINAL ANSWER: 42.')\n</code>",
    ])

    class FakeModel:
        model_id = "fake"

        def generate(self, messages, stop_sequences=None, **kwargs):
            return ChatMessage(role=MessageRole.ASSISTANT, content=next(replies))

        def __call__(self, *a, **k):
            return self.generate(*a, **k)

        def to_dict(self):
            return {}

    monkeypatch.setattr(manager, "_model", lambda model_id: FakeModel())
    monkeypatch.setattr(manager.config, "PLANNING_INTERVAL", None)
    out = manager.solve("What is six times seven?")
    assert out["answer"] == "42"
    assert out["state"] == "success"


def test_lenient_parser_accepts_invoke_markup():
    from agent.manager import _parse_code_blobs_lenient

    text = 'Thought: run it\n<invoke name="python_interpreter">\n<parameter name="code">x = 1\nprint(x)</parameter>\n</invoke>'
    assert _parse_code_blobs_lenient(text, ("<code>", "</code>")) == "x = 1\nprint(x)"
    assert _parse_code_blobs_lenient("<code>\ny = 2\n</code>", ("<code>", "</code>")).strip() == "y = 2"
