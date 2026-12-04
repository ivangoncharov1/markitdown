"""Fast Excel -> Markdown via python-calamine (Rust), without pandas' NaN / "Unnamed: N" noise.

Each sheet becomes "## <sheet name>". Inside a sheet, blocks of rows separated by empty
rows are handled separately: leading rows with a single filled cell (titles, notes) become
plain text, the rest becomes a table whose header is the block's first row.
Empty rows and columns are dropped.
"""

from datetime import date, datetime, time
from pathlib import Path

from python_calamine import CalamineWorkbook

EXCEL_SUFFIXES = {".xlsx", ".xlsm", ".xlsb", ".xls", ".ods"}


def cell_text(v) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))
        if abs(v) < 1:
            return f"{v:.4g}"  # shares / percents: 4 significant digits
        return f"{v:.2f}".rstrip("0").rstrip(".")
    if isinstance(v, datetime):
        return v.date().isoformat() if v.time() == time(0) else v.isoformat(sep=" ", timespec="minutes")
    if isinstance(v, (date, time)):
        return v.isoformat()
    return str(v).strip().replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def blocks(rows: list[list[str]]):
    """Split rows into runs separated by empty rows."""
    run = []
    for r in rows:
        if any(r):
            run.append(r)
        elif run:
            yield run
            run = []
    if run:
        yield run


def table_md(rows: list[list[str]]) -> str:
    keep = [i for i in range(max(map(len, rows))) if any(i < len(r) and r[i] for r in rows)]
    rows = [[r[i] if i < len(r) else "" for i in keep] for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * len(keep)]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def block_md(rows: list[list[str]]) -> str:
    out = []
    while rows and sum(1 for c in rows[0] if c) == 1:
        out.append(next(c for c in rows[0] if c))
        rows = rows[1:]
    if rows:
        out.append(table_md(rows))
    return "\n\n".join(out)


def convert(path: str | Path) -> str:
    wb = CalamineWorkbook.from_path(str(path))
    parts = []
    for name in wb.sheet_names:
        rows = wb.get_sheet_by_name(name).to_python(skip_empty_area=True)
        body = [block_md(b) for b in blocks([[cell_text(v) for v in r] for r in rows])]
        parts.append(f"## {name}\n\n" + "\n\n".join(body))
    return "\n\n".join(parts) + "\n"
