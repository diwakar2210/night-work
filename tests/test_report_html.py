"""Canonical morning report: one template for every harness, rendered to
a self-contained result.html (stdlib only) at wrap-up."""

from conftest import REPO_ROOT, SCRIPTS, run_py

TEMPLATE = REPO_ROOT / "plugins" / "night-work" / "templates" / "report.md"
RENDERER = SCRIPTS / "report-html.py"

SECTIONS = [
    "## Outcome",
    "## Items",
    "## Test audit",
    "## Guard interactions",
    "## Decisions needed",
    "## Budget",
    "## Deferred / next shift",
]


def test_report_template_has_canonical_sections():
    text = TEMPLATE.read_text(encoding="utf-8")
    for section in SECTIONS:
        assert section in text, f"report template missing {section}"
    assert "Time source" in text  # verified/unverified is always recorded


SAMPLE = """# Night Shift Report — 2026-12-14

**Goal:** fix the login <script>alert(1)</script> flow

## Items

| Ref | Title | Status | Commit | Evidence |
|-----|-------|--------|--------|----------|
| T-001 | login flow | DONE | `abc1234` | `pytest -q` green |

- a bullet with `code`
- another

```text
raw <html> inside fences stays escaped
```
"""


def test_report_html_renders_and_escapes(tmp_path):
    src = tmp_path / "result.md"
    dst = tmp_path / "result.html"
    src.write_text(SAMPLE, encoding="utf-8")
    out = run_py(RENDERER, [str(src), str(dst)], cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    doc = dst.read_text(encoding="utf-8")
    assert "<h2>" in doc and "Night Shift Report" in doc
    assert "<table>" in doc and "<th>Ref</th>" in doc
    assert "<li>" in doc
    assert "<pre>" in doc
    assert "<script>alert" not in doc  # report content is data, never markup
    assert "&lt;script&gt;" in doc
    assert "raw &lt;html&gt;" in doc


def test_report_html_usage_error(tmp_path):
    out = run_py(RENDERER, [], cwd=tmp_path)
    assert out.returncode == 2