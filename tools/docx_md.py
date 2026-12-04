"""Word (.docx) -> Markdown: markitdown's mammoth pipeline with three fixes.

1. Tables: merged cells (colspan / rowspan) are expanded into a proper grid, and a multi-row
   header (e.g. "2023" over "Б | О") becomes one header row ("2023 Б | 2023 О").
   markitdown drops vertically merged cells, which shifts the rest of the row left.
2. Table of contents (links to #_Toc... with page numbers) is removed - headings already say it.
3. Native Word charts, which markitdown silently drops, become a table of their data.
"""

import io
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import mammoth
from bs4 import BeautifulSoup
from markitdown.converter_utils.docx.pre_process import pre_process_docx
from markitdown.converters._markdownify import _CustomMarkdownify

from xlsx_md import cell_text

NS = {
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}
CHART_MARK = "CHARTMARK{}CHARTMARK"
TOC_TITLES = {"ОГЛАВЛЕНИЕ", "СОДЕРЖАНИЕ", "CONTENTS", "TABLE OF CONTENTS"}


def cell_md(el) -> str:
    return " ".join(el.get_text(" ").split()).replace("|", "\\|")


def table_grid(table) -> tuple[list[list[str]], int]:
    """Expand a <table> into a rectangular grid; return (grid, number of header rows)."""
    trs = [tr for tr in table.find_all("tr") if tr.find_parent("table") is table]
    if not trs:
        return [], 0
    first = trs[0].find_all(["td", "th"], recursive=False)
    head = max((int(c.get("rowspan", 1)) for c in first), default=1)
    grid, spans = [], {}  # spans: col -> [text, rows left]
    for r, tr in enumerate(trs):
        cells = tr.find_all(["td", "th"], recursive=False)
        row, col, i = [], 0, 0
        while i < len(cells) or any(k >= col for k in spans):
            if col in spans:
                row.append(spans[col][0])
                spans[col][1] -= 1
                if not spans[col][1]:
                    del spans[col]
                col += 1
                continue
            if i >= len(cells):
                row.append("")
                col += 1
                continue
            c = cells[i]
            i += 1
            text = cell_md(c)
            cs, rs = int(c.get("colspan", 1)), int(c.get("rowspan", 1))
            for k in range(cs):
                # header: repeat over the span so column titles can be joined; body: first cell only
                v = text if (k == 0 or r < head) else ""
                row.append(v)
                if rs > 1:
                    spans[col] = [v, rs - 1]
                col += 1
        grid.append(row)
    width = max(map(len, grid))
    return [r + [""] * (width - len(r)) for r in grid], min(head, len(grid))


def table_md(table) -> str:
    grid, head = table_grid(table)
    if not grid:
        return ""
    header = []
    for col in range(len(grid[0])):
        parts = []
        for r in range(head):
            if grid[r][col] and grid[r][col] not in parts:
                parts.append(grid[r][col])
        header.append(" ".join(parts))
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(r) + " |" for r in grid[head:]]
    return "\n".join(lines)


class _DocxMarkdownify(_CustomMarkdownify):
    def convert_table(self, el, text, parent_tags):
        return "\n\n" + table_md(el) + "\n\n"


def title_text(el) -> str:
    t = el.find("c:title", NS) if el is not None else None
    return " ".join("".join(x.text or "" for x in t.iter(f"{{{NS['a']}}}t")).split()) if t is not None else ""


def chart_md(xml: bytes) -> str:
    root = ET.fromstring(xml)
    title = title_text(root.find("c:chart", NS))
    axes = {}  # "x" / "y" -> axis title, by axis position (bottom/top = x)
    for ax in root.iter():
        pos = ax.find("c:axPos", NS)
        if pos is not None:
            axes.setdefault("x" if pos.get("val") in ("b", "t") else "y", title_text(ax))
    scatter = root.find(".//c:scatterChart", NS) is not None or root.find(".//c:bubbleChart", NS) is not None
    cats, series = {}, []
    for n, ser in enumerate(root.iter(f"{{{NS['c']}}}ser"), 1):
        name = "".join(v.text or "" for v in ser.findall("c:tx//c:v", NS)) or axes.get("y") or f"Ряд {n}"
        for pt in ser.findall("c:cat//c:pt", NS) + ser.findall("c:xVal//c:pt", NS):
            cats.setdefault(int(pt.get("idx")), pt.findtext("c:v", "", NS))
        vals = {}
        for pt in ser.findall("c:val//c:pt", NS) + ser.findall("c:yVal//c:pt", NS):
            v = pt.findtext("c:v", "", NS)
            try:
                v = cell_text(float(v))
            except ValueError:
                pass
            vals[int(pt.get("idx"))] = v
        series.append((name, vals))
    idx = sorted(set(cats) | {i for _, vals in series for i in vals})
    first = axes.get("x") or ("X" if scatter else "Категория")
    lines = [f"| {first} | " + " | ".join(s for s, _ in series) + " |", "|" + " --- |" * (len(series) + 1)]
    lines += ["| " + " | ".join([cats.get(i, "")] + [vals.get(i, "") for _, vals in series]) + " |" for i in idx]
    return f"*Данные диаграммы{': ' + title if title else ''}*\n\n" + "\n".join(lines)


def mark_charts(data: bytes) -> tuple[bytes, dict[str, str]]:
    """Replace chart drawings with text markers; return (new docx bytes, marker id -> chart markdown)."""
    zin = zipfile.ZipFile(io.BytesIO(data))
    doc = zin.read("word/document.xml").decode("utf-8")
    rels = zin.read("word/_rels/document.xml.rels").decode("utf-8")
    targets = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="(charts/[^"]+)"', rels))
    targets.update({k: v for v, k in re.findall(r'Target="(charts/[^"]+)"[^>]*Id="(rId\d+)"', rels)})
    charts = {}

    def repl(m):
        rid = m.group(1)
        if rid not in targets:
            return m.group(0)
        charts[rid] = chart_md(zin.read("word/" + targets[rid]))
        return f"<w:t>{CHART_MARK.format(rid)}</w:t>"

    new_doc = re.sub(r"<w:drawing>(?:(?!</w:drawing>).)*?<c:chart\b[^>]*?r:id=\"(rId\d+)\"(?:(?!</w:drawing>).)*?</w:drawing>",
                     repl, doc, flags=re.S)
    if not charts:
        return data, {}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item, new_doc if item.filename == "word/document.xml" else zin.read(item.filename))
    return out.getvalue(), charts


def drop_toc(soup) -> None:
    links = soup.find_all("a", href=re.compile(r"^#_Toc"))
    for a in links:
        p = a.find_parent("p")
        if p and p.get_text(strip=True) == a.get_text(strip=True):
            p.decompose()
    if links:
        for p in soup.find_all(["p", "h1", "h2"]):
            if p.get_text(strip=True).upper() in TOC_TITLES:
                p.decompose()
                break


def convert(path: str | Path) -> str:
    data, charts = mark_charts(Path(path).read_bytes())
    stream = io.BytesIO(data)
    # markitdown's formula (OMML -> LaTeX) pass costs ~1 s on a big document; run it only if there are formulas
    if b"oMath" in zipfile.ZipFile(stream).read("word/document.xml"):
        stream = pre_process_docx(stream)
    stream.seek(0)
    html = mammoth.convert_to_html(stream).value
    soup = BeautifulSoup(html, "html.parser")
    drop_toc(soup)
    text = _DocxMarkdownify().convert_soup(soup)
    for rid, md in charts.items():
        text = text.replace(CHART_MARK.format(rid), "\n\n" + md + "\n\n")
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
