"""Turn ANSI transcripts into terminal previews for the docs.

Each tools/docs/transcripts/<name>.ansi becomes docs/snippets/terminal/<name>.html,
included in pages with:  --8<-- "snippets/terminal/<name>.html"

A transcript may start with a "$ <command>" line, shown as the prompt.
Capture new transcripts with color forced, e.g.:
    FORCE_COLOR=1 python -m condor run --no-run > tools/docs/transcripts/x.ansi
"""

import html
import re
from pathlib import Path
from string import Template

HERE = Path(__file__).parent
OUT = HERE.parents[1] / "docs" / "snippets" / "terminal"
SGR = re.compile(r"\x1b\[([0-9;]*)m")
CLASSES = {"1": "t-b", "2": "t-d", "31": "t-red", "32": "t-green", "33": "t-yellow",
           "35": "t-magenta", "36": "t-cyan", "37": "t-d"}


def ansi_to_html(text: str) -> str:
    out, depth, pos = [], 0, 0
    for m in SGR.finditer(text):
        out.append(html.escape(text[pos:m.start()]))
        pos = m.end()
        for code in (m.group(1) or "0").split(";"):
            if code in ("0", ""):
                out.append("</span>" * depth)
                depth = 0
            elif code in CLASSES:
                out.append(f'<span class="{CLASSES[code]}">')
                depth += 1
    out.append(html.escape(text[pos:]))
    out.append("</span>" * depth)
    return "".join(out)


def render(text: str, title: str = "terminal") -> str:
    prompt = ""
    lines = text.rstrip("\n").split("\n")
    if lines and lines[0].startswith("$ "):
        prompt = Template((HERE / "terminal_prompt.html").read_text().strip()).substitute(
            command=html.escape(lines.pop(0)[2:])) + "\n"
    page = Template((HERE / "terminal.html").read_text())
    return page.substitute(title=html.escape(title), prompt=prompt,
                           body=ansi_to_html("\n".join(lines)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for src in sorted((HERE / "transcripts").glob("*.ansi")):
        dst = OUT / f"{src.stem}.html"
        dst.write_text(render(src.read_text(encoding="utf-8")), encoding="utf-8")
        print(f"{src.name} -> {dst.relative_to(OUT.parents[2])}")


if __name__ == "__main__":
    main()
