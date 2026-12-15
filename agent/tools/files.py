"""Tools for the file attached to a question (Excel/CSV, PDF, Word, PowerPoint, text/code, JSON, zip)."""

import json
import os
import zipfile

from smolagents import tool

from agent.config import truncate

TEXT_EXTENSIONS = {".txt", ".py", ".md", ".json", ".jsonld", ".xml", ".html", ".csv", ".tsv", ".js", ".ts", ".sql", ".yaml", ".yml"}


@tool
def inspect_file(file_path: str) -> str:
    """Read an attached file and return its contents as text. Handles Excel (.xlsx/.xls, every sheet), CSV,
    PDF, Word (.docx), PowerPoint (.pptx), zip archives (lists and reads members) and text/code/JSON files.
    For images, audio or video use the media tools instead.

    Args:
        file_path: Local path of the file to read.
    """
    if not os.path.exists(file_path):
        return f"Error: no file at {file_path}"
    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext in (".xlsx", ".xls", ".xlsm"):
            return truncate(_read_excel(file_path))
        if ext == ".pdf":
            return truncate(_read_pdf(file_path))
        if ext == ".docx":
            import docx

            doc = docx.Document(file_path)
            parts = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))
            return truncate("\n".join(parts))
        if ext == ".pptx":
            from pptx import Presentation

            out = []
            for i, slide in enumerate(Presentation(file_path).slides, 1):
                texts = [sh.text_frame.text for sh in slide.shapes if sh.has_text_frame]
                out.append(f"--- Slide {i} ---\n" + "\n".join(texts))
            return truncate("\n".join(out))
        if ext == ".zip":
            return truncate(_read_zip(file_path))
        if ext in TEXT_EXTENSIONS or ext == "":
            with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
                return truncate(fh.read())
        return (
            f"Error: {ext} files are not read as text. Use describe_image for images, "
            "transcribe_audio for audio, or analyze_video for video."
        )
    except Exception as exc:  # errors are observations, so the agent can try another route
        return f"Error reading {file_path}: {type(exc).__name__}: {exc}"


def _read_excel(path: str) -> str:
    import pandas as pd

    out = []
    sheets = pd.read_excel(path, sheet_name=None)
    for name, df in sheets.items():
        out.append(f"--- Sheet '{name}' ({df.shape[0]} rows x {df.shape[1]} cols) ---")
        out.append(df.to_csv(index=False))
    out.append(
        "Tip: load it in Python with pandas.read_excel(path, sheet_name=None) for exact calculations. "
        "Cell colours are not shown here; use excel_cell_details if colours or formatting matter."
    )
    return "\n".join(out)


def _read_pdf(path: str) -> str:
    from pypdf import PdfReader

    reader = PdfReader(path)
    return "\n".join(f"--- Page {i} ---\n{page.extract_text() or ''}" for i, page in enumerate(reader.pages, 1))


def _read_zip(path: str) -> str:
    out = []
    folder = path + "_unzipped"
    with zipfile.ZipFile(path) as zf:
        zf.extractall(folder)
        names = zf.namelist()
    out.append(f"Extracted {len(names)} files to {folder}: {names}")
    for name in names:
        member = os.path.join(folder, name)
        if os.path.isfile(member):
            out.append(f"=== {name} ===\n{inspect_file(member)}")
    return "\n".join(out)


@tool
def excel_cell_details(file_path: str, sheet_name: str = "") -> str:
    """List every non-empty cell of an Excel sheet with its value and fill colour (hex). Use this when a
    question depends on cell colours, positions or formatting, not just values.

    Args:
        file_path: Local path of the .xlsx file.
        sheet_name: Sheet to read; leave empty for the first sheet.
    """
    try:
        from openpyxl import load_workbook

        wb = load_workbook(file_path, data_only=True)
        ws = wb[sheet_name] if sheet_name else wb.worksheets[0]
        rows = []
        for row in ws.iter_rows():
            for cell in row:
                fill = cell.fill.fgColor.rgb if cell.fill and cell.fill.fill_type else None
                if cell.value is not None or fill:
                    rows.append({"cell": cell.coordinate, "value": cell.value, "fill": fill})
        return truncate(json.dumps(rows, default=str))
    except Exception as exc:
        return f"Error reading cells: {type(exc).__name__}: {exc}"
