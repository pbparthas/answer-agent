"""Final clean-up of the agent's answer for exact-match scoring.

Only formatting is touched here, never content: prefixes, wrapping quotes, trailing full stops,
thousands separators in plain numbers, and stray whitespace.
"""

import re

_PREFIXES = re.compile(
    r"^\s*(final answer|the final answer is|the answer is|answer)\s*[:\-]?\s*", re.IGNORECASE
)
_NUMBER_WITH_COMMAS = re.compile(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$")


def clean_answer(raw) -> str:
    if raw is None:
        return ""
    text = str(raw).strip()
    # Keep only the first line if the model added an explanation below the answer.
    if "\n" in text:
        text = text.splitlines()[0].strip()
    text = _PREFIXES.sub("", text)
    # Strip matching wrapping quotes or backticks.
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`":
        text = text[1:-1].strip()
    # Trailing full stop (but keep decimals and abbreviations like "U.S.").
    if text.endswith(".") and not re.search(r"\b[A-Z]\.$", text):
        text = text[:-1].rstrip()
    # "1,234,567" -> "1234567" for a bare number.
    if _NUMBER_WITH_COMMAS.match(text):
        text = text.replace(",", "")
    # "12.0" -> "12" for a bare float with a zero fraction.
    if re.fullmatch(r"-?\d+\.0+", text):
        text = text.split(".")[0]
    # Normalise list spacing: "a,b ,c" -> "a, b, c".
    if "," in text and not re.fullmatch(r"-?\d+(,\d+)+", text):
        text = ", ".join(part.strip() for part in text.split(","))
    return text.strip()


def answer_is_well_formed(final_answer, memory=None, agent=None) -> bool:
    """smolagents final_answer_check: reject empty or explanation-style answers so the agent retries."""
    text = "" if final_answer is None else str(final_answer).strip()
    if not text:
        raise ValueError("The final answer is empty. Give the exact answer only.")
    if len(text) > 300 or text.count("\n") > 2:
        raise ValueError("The final answer looks like an explanation. Give only the short exact answer.")
    return True
