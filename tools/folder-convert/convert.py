"""Convert every file in a folder (and its subfolders) to Markdown with markitdown.

Usage:
    python convert.py <folder>

Results go to <folder>\\markdown\\, keeping the same subfolder layout.
Originals are never touched.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from anymd import to_markdown  # noqa: E402

OUT_DIR = "markdown"
SKIP_SUFFIXES = {".md", ".tmp", ".lnk", ".ini"}


def main() -> None:
    if len(sys.argv) > 1:
        raw = sys.argv[1]
    else:
        raw = input("Путь к папке: ")
    src = Path(raw.strip().strip('"')).expanduser()
    if not src.is_dir():
        sys.exit(f"Папка не найдена: {src}")

    out_root = src / OUT_DIR
    files = [
        p
        for p in sorted(src.rglob("*"))
        if p.is_file()
        and out_root not in p.parents
        and not p.name.startswith(("~$", "."))
        and p.suffix.lower() not in SKIP_SUFFIXES
    ]
    if not files:
        sys.exit(f"В {src} нет файлов для конвертации.")

    ok, empty, failed = 0, [], []
    for p in files:
        rel = p.relative_to(src)
        try:
            text = to_markdown(p)
        except Exception as e:
            failed.append(rel)
            print(f"FAIL   {rel}: {e}")
            continue
        if not text.strip():
            empty.append(rel)
            print(f"EMPTY  {rel}")
            continue
        dest = out_root / rel.with_suffix(rel.suffix + ".md")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8-sig")  # BOM: iPhone otherwise misreads Cyrillic
        ok += 1
        print(f"OK     {rel}")

    print()
    print(f"Готово: {ok} из {len(files)} -> {out_root}")
    if empty:
        print(f"Пустой текст (скорее всего сканы без текстового слоя): {len(empty)}")
    if failed:
        print(f"Не получилось: {len(failed)}")


if __name__ == "__main__":
    main()
