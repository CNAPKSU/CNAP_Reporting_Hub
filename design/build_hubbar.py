"""Build static/css/hubbar.css: the Member Hub header's styles, for the reporting and Administration pages.

MW 2026-11-29: the reporting pages keep the larger site's menu bar. The header (templates/hub/_header.html) is
styled by static/hub/hub.css and static/hub/system.css, which also style whole Hub pages. This script copies
only the header's rules, scopes every one of them under .hdr, and turns the Hub's :root colors into .hdr
colors, so the reporting pages' own styles stay as they are.

Run it again after changing the header's look in hub.css or system.css:
    python design/build_hubbar.py
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / "static/hub/hub.css", ROOT / "static/hub/system.css"]
OUT = ROOT / "static/css/hubbar.css"

# Selectors that belong to the header
HEADER = re.compile(
    r"(^|[\s>+~,(])(header|\.(hdr|acct|acct-menu|acct-who|rb-[a-z-]+|hn-app|wrap|brand|brand-mark|nav|tools|mywork|avatar|count))(?![\w-])"
)
# Selectors that must never be copied, even though they mention a header class
SKIP = re.compile(r"\[data-look|\.otp|\.hn(?![\w-])|\.hn-(?!app)|\.fp-|\.spine|\.sv-|\.cm-|\.greet|\.guide|body\.|html")

# Rules already scoped to the header with the extra weight they need on the reporting pages
OWN = re.compile(r"html body \.hdr(?![\w-])")


def blocks(css):
    """Yield (prelude, body) for each top-level block; body is the text inside the braces."""
    i, n = 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            return
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        yield prelude, css[j + 1 : k - 1]
        i = k


def scope(sel):
    sel = sel.strip()
    if sel == ":root":
        return ".hdr"
    if sel.startswith(".hdr") or sel.startswith("header"):
        return sel
    return ".hdr " + sel


def pick(css):
    out = []
    for prelude, body in blocks(re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        if prelude.startswith("@font-face"):
            out.append(f"{prelude}{{{body}}}")
        elif prelude.startswith("@media") or prelude.startswith("@supports"):
            inner = pick(body)
            if inner:
                out.append(prelude + "{" + "".join(inner) + "}")
        elif prelude.startswith("@"):
            continue
        else:
            sels = [s for s in prelude.split(",") if s.strip()]
            if [s for s in sels if s.strip() == ":root"] and len(sels) == 1:
                out.append(".hdr{" + body + "}")
                continue
            # Rules written as "html body .hdr ..." are header-only by construction (the account menu, the Menu
            # button): copy them as they are. Skipping them dropped the Menu button's styles (MW 2026-12-16).
            keep = [
                s.strip() if OWN.match(s.strip()) else scope(s)
                for s in sels
                if OWN.match(s.strip()) or (HEADER.search(s) and not SKIP.search(s))
            ]
            if keep:
                out.append(",".join(keep) + "{" + body + "}")
    return out


def build():
    """The header stylesheet as text. tests/test_static_integrity.py checks the committed file matches it."""
    parts = [
        "/* Built by design/build_hubbar.py from static/hub/hub.css and static/hub/system.css. Do not edit by hand.\n"
        "   The Member Hub header on the reporting and Administration pages (MW 2026-11-29). */\n",
        # the reporting pages' own button and link styles stay out of the header
        ".hdr button{font:inherit;color:inherit;background:none;border:0;margin:0;padding:0;box-shadow:none;min-height:0;cursor:pointer}"
        ".hdr a{text-decoration:none;box-shadow:none}.hdr p{margin:0}.hdr form{margin:0}"
        ".hdr{font-family:var(--sans);color:var(--ink);font-size:16px;line-height:1.6;-webkit-font-smoothing:antialiased}"
        ".hdr *,.hdr *::before,.hdr *::after{box-sizing:border-box}\n",
    ]
    for src in SOURCES:
        css = src.read_text()
        fonts_base = "../hub/"
        css = css.replace('url("fonts/', f'url("{fonts_base}fonts/')
        parts.append(f"/* from {src.name} */\n" + "\n".join(pick(css)) + "\n")
    # Last: the reporting pages style their own logo and avatar with the same class names (.brand, .avatar).
    # These put the header's back exactly as on the Hub pages (MW 2026-11-30: "the padding is messed up around
    # the logo in the reporting").
    parts.append(
        "html body .hdr .brand{padding:0!important;margin:0;border:0!important;font:inherit!important;letter-spacing:normal!important;color:inherit}"
        "html body .hdr .brand small{margin:0!important;font-family:inherit!important;font-weight:400!important;opacity:1}"
        "html body .hdr .avatar{width:34px!important;height:34px!important;padding:1px 6px!important;font:600 12px/12px var(--sans)!important;letter-spacing:.24px!important}\n"
    )
    return "".join(parts)


def main():
    OUT.write_text(build())
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
