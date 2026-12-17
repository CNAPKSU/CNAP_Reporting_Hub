"""Stylesheet guards (MW 2026-12-16: "we've continued to find important gaps"). Every test passed while two lost
braces switched off CSS rules on the live site, and while a rebuild of the admin header dropped 15 rules. These
check the files themselves, before anything reaches the Hub."""

import importlib.util
import re
from pathlib import Path

import pytest
from django.conf import settings

ROOT = Path(settings.BASE_DIR)
CSS = sorted(p for p in (ROOT / "static").rglob("*.css") if "vendor" not in p.parts)


def _strip(css):
    """Remove comments and quoted strings, which may hold braces that don't count."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return re.sub(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'", '""', css)


@pytest.mark.parametrize("path", CSS, ids=lambda p: str(p.relative_to(ROOT)))
def test_every_stylesheet_has_balanced_braces(path):
    """An extra "}" makes the browser drop the next rule; a missing one swallows every rule after it into the
    block above (both happened on 2026-12-16, after merges)."""
    depth = 0
    for n, line in enumerate(_strip(path.read_text()).split("\n"), 1):
        depth += line.count("{") - line.count("}")
        assert depth >= 0, f"{path.name}: an extra closing brace at line {n}"
    assert depth == 0, f"{path.name}: {depth} block(s) never closed"


def _build_hubbar():
    spec = importlib.util.spec_from_file_location("build_hubbar", ROOT / "design/build_hubbar.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.build()


def test_admin_header_stylesheet_is_up_to_date():
    """static/css/hubbar.css is built from hub.css and system.css. If one of those changes and the build isn't
    rerun, or the file is edited by hand, admin pages' header drifts from the Hub's."""
    built = _build_hubbar()
    committed = (ROOT / "static/css/hubbar.css").read_text()
    assert committed == built, "Run python design/build_hubbar.py and commit static/css/hubbar.css"


def test_header_only_rules_reach_the_admin_header():
    """Every "html body .hdr" rule in the Hub's stylesheets is in hubbar.css (MW 2026-12-16: a rebuild once
    dropped all 15, and the Menu button showed unstyled on admin pages)."""
    hubbar = (ROOT / "static/css/hubbar.css").read_text()
    for name in ("hub.css", "system.css"):
        src = _strip((ROOT / "static/hub" / name).read_text())
        for sel in set(re.findall(r"html body \.hdr[^{,]*", src)):
            assert sel.strip() in hubbar, f"{sel.strip()} (from {name}) is missing from hubbar.css"
