"""Django's {# #} comments must open and close on the same line.

One that runs over several lines is printed as text, which put a developer
note at the top of every Hub email (MW 2026-12-05). Longer notes use
{% comment %} ... {% endcomment %}.
"""

import re
from pathlib import Path

from django.template.loader import render_to_string

ROOT = Path(__file__).resolve().parent.parent
OPEN_WITHOUT_CLOSE = re.compile(r"\{#(?!.*#\})")


def _template_files():
    for folder in (ROOT / "templates", ROOT / "apps"):
        for path in folder.rglob("*"):
            if path.suffix in {".html", ".txt"} and "templates" in path.parts:
                yield path


def test_no_comment_spans_several_lines():
    bad = []
    for path in _template_files():
        in_block = False
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "{% comment" in line:
                in_block = True
            if not in_block and OPEN_WITHOUT_CLOSE.search(line):
                bad.append(f"{path.relative_to(ROOT)}:{number}")
            if "{% endcomment %}" in line:
                in_block = False
    assert not bad, "Use {% comment %} for notes longer than one line: " + ", ".join(bad)


def test_email_button_shows_no_note():
    html = render_to_string("email/_button.html", {"url": "https://example.org", "label": "Open"})
    assert "Outlook on Windows" not in html
    assert "{#" not in html
    assert ">Open</a>" in html
