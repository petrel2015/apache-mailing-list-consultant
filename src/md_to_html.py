"""Wrap a generated Markdown report into a self-contained HTML file.

The output is a single ``.html`` with inline CSS - no external assets - so it
can be emailed, opened in any browser, or attached to a wiki page without
breaking styles. Uses the ``markdown`` library with table + fenced-code
extensions for good defaults.

Output language follows the user's question language (the skill decides what
language to write the Markdown in). This module mirrors that choice into the
HTML ``<html lang="...">`` attribute: pass ``lang`` explicitly, or let it be
auto-detected from the Markdown content (defaults to ``en`` if unclear).
"""

import re
import sys
from pathlib import Path

import markdown


# Inline CSS tuned for technical reports: readable line length, clear headings,
# monospace code, star-friendly lists. Kept small on purpose.
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{
    --fg: #1f2328;
    --muted: #57606a;
    --accent: #0969da;
    --border: #d0d7de;
    --bg: #ffffff;
    --code-bg: #f6f8fa;
  }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
                 "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    color: var(--fg);
    background: var(--bg);
    max-width: 820px;
    margin: 2rem auto;
    padding: 0 1.25rem;
    line-height: 1.7;
    font-size: 16px;
  }}
  h1 {{ font-size: 1.7rem; border-bottom: 2px solid var(--border); padding-bottom: .4rem; }}
  h2 {{ font-size: 1.35rem; margin-top: 2rem; border-bottom: 1px solid var(--border); padding-bottom: .3rem; }}
  h3 {{ font-size: 1.15rem; margin-top: 1.6rem; }}
  h4 {{ font-size: 1rem; color: var(--muted); margin-top: 1.2rem; }}
  a {{ color: var(--accent); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  code {{
    font-family: "SF Mono", Menlo, Consolas, monospace;
    background: var(--code-bg);
    padding: 0.15em 0.35em;
    border-radius: 4px;
    font-size: 0.9em;
  }}
  hr {{ border: none; border-top: 1px solid var(--border); margin: 2rem 0; }}
  blockquote {{
    border-left: 3px solid var(--border);
    margin: 1rem 0;
    padding: 0.2rem 1rem;
    color: var(--muted);
  }}
  table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; }}
  th, td {{ border: 1px solid var(--border); padding: 0.5rem 0.75rem; text-align: left; }}
  th {{ background: var(--code-bg); }}
  ul, ol {{ padding-left: 1.5rem; }}
  li {{ margin: 0.25rem 0; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def _detect_lang(text: str) -> str:
    """Guess the dominant language of ``text`` and return an HTML lang code.

    Heuristic by script (good enough for ``<html lang>`` - this only affects
    browser hyphenation/font hints, not content). CJK ranges are checked
    first because Latin text commonly coexists with them.
    """
    # Strip code blocks and inline code so English identifiers inside `...`
    # don't skew the count.
    cleaned = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    cleaned = re.sub(r"`[^`]*`", " ", cleaned)

    cjk = sum(1 for ch in cleaned if "\u3040" <= ch <= "\u30ff")  # Hiragana/Katakana
    if cjk > 5:
        return "ja"
    if sum(1 for ch in cleaned if "\uac00" <= ch <= "\ud7af") > 5:  # Hangul
        return "ko"
    hans = sum(1 for ch in cleaned if "\u4e00" <= ch <= "\u9fff")  # Han
    if hans > 5:
        return "zh-CN"
    return "en"


def md_to_html(
    md_path: Path,
    html_path: Path | None = None,
    lang: str | None = None,
) -> Path:
    """Convert a Markdown file to a self-contained HTML file.

    Args:
        md_path: Source ``.md`` file.
        html_path: Destination ``.html``. Defaults to the same name with a
            ``.html`` extension next to the source.
        lang: HTML ``lang`` attribute (e.g. ``"zh-CN"``, ``"en"``, ``"ja"``).
            If ``None``, it is auto-detected from the Markdown content.

    Returns:
        The path to the written HTML file.
    """
    md_path = Path(md_path)
    if html_path is None:
        html_path = md_path.with_suffix(".html")

    md_text = md_path.read_text(encoding="utf-8")
    body_html = markdown.markdown(
        md_text,
        extensions=["extra", "tables", "fenced_code", "sane_lists", "toc"],
    )

    if lang is None:
        lang = _detect_lang(md_text)

    # Derive a <title> from the first H1, falling back to the filename.
    title = md_path.stem
    for line in md_text.splitlines():
        if line.startswith("# "):
            title = line.lstrip("# ").strip()
            break

    html = HTML_TEMPLATE.format(title=title, body=body_html, lang=lang)
    html_path.write_text(html, encoding="utf-8")
    return html_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m src.md_to_html <report.md> [output.html] [lang]")
        sys.exit(1)
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    lang_arg = sys.argv[3] if len(sys.argv) > 3 else None
    result = md_to_html(Path(sys.argv[1]), out, lang=lang_arg)
    print(f"HTML written to: {result}")
