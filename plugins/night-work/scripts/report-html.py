#!/usr/bin/env python3
"""report-html.py — render a night-work result.md into a self-contained
result.html (no dependencies, stdlib only) for a quick browser look at
wake-up. Usage: report-html.py <result.md> [out.html]

Deliberately tiny: headings, paragraphs, lists, fenced code, tables,
inline code/bold/italic/links. Everything renders as escaped text —
the input is an agent's report file, treated as data, never markup.
"""

import html
import re
import sys


def inline(text):
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def render(md):
    lines = md.splitlines()
    out = []
    i = 0
    in_list = None
    in_code = False
    code_buf = []
    para = []

    def flush_para():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    def close_list():
        nonlocal in_list
        if in_list:
            out.append(f"</{in_list}>")
            in_list = None

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_para()
            close_list()
            if in_code:
                out.append("<pre>" + html.escape("\n".join(code_buf)) + "</pre>")
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue

        # tables: header row followed by a |---| separator row
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(
            r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]
        ):
            flush_para()
            close_list()
            rows = []
            header = [c.strip() for c in stripped.strip("|").split("|")]
            rows.append(("th", header))
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(("td", [c.strip() for c in lines[i].strip().strip("|").split("|")]))
                i += 1
            tbl = ["<table>"]
            for tag, cells in rows:
                tbl.append("<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in cells) + "</tr>")
            tbl.append("</table>")
            out.append("\n".join(tbl))
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush_para()
            close_list()
            level = len(m.group(1)) + 1  # page title is h1 -> report h1 becomes h2
            out.append(f"<h{level}>{inline(m.group(2).strip())}</h{level}>")
            i += 1
            continue

        m = re.match(r"^\s*[-*]\s+(.*)$", line)
        if m:
            flush_para()
            if in_list != "ul":
                close_list()
                out.append("<ul>")
                in_list = "ul"
            out.append(f"<li>{inline(m.group(1))}</li>")
            i += 1
            continue

        m = re.match(r"^\s*\d+\.\s+(.*)$", line)
        if m:
            flush_para()
            if in_list != "ol":
                close_list()
                out.append("<ol>")
                in_list = "ol"
            out.append(f"<li>{inline(m.group(1))}</li>")
            i += 1
            continue

        if not stripped:
            flush_para()
            close_list()
            i += 1
            continue

        para.append(stripped)
        i += 1

    flush_para()
    close_list()
    if in_code and code_buf:
        out.append("<pre>" + html.escape("\n".join(code_buf)) + "</pre>")
    return "\n".join(out)


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Night Shift Report</title>
<style>
  body { font-family: -apple-system, system-ui, Segoe UI, Roboto, sans-serif;
         max-width: 860px; margin: 2rem auto; padding: 0 1rem; line-height: 1.55;
         color: #1a1a2e; background: #fbfbfd; }
  h2 { margin-top: 2rem; }
  table { border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: .95em; }
  th, td { border: 1px solid #d8d8e2; padding: .4rem .6rem; text-align: left; vertical-align: top; }
  th { background: #ececf4; }
  code { background: #ececf4; padding: .1em .35em; border-radius: 4px; font-size: .92em; }
  pre { background: #12121f; color: #e8e8f4; padding: 1rem; border-radius: 8px; overflow-x: auto; }
  pre code { background: none; padding: 0; }
  a { color: #3355cc; }
</style>
</head>
<body>
<!-- BODY -->
</body>
</html>
"""


def main():
    if len(sys.argv) < 2:
        print("usage: report-html.py <result.md> [out.html]", file=sys.stderr)
        return 2
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else "result.html"
    with open(src, encoding="utf-8") as fh:
        md = fh.read()
    with open(dst, "w", encoding="utf-8") as fh:
        fh.write(PAGE.replace("<!-- BODY -->", render(md)))
    print(dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())