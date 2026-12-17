"""Layout guards in a real browser (MW 2026-12-16: "we've continued to find important gaps"). The pages rendered
and every test passed while the header ran off the right edge at half-screen widths, Community left an empty band
beside its profile card, a stray "Menu" box showed on admin pages, and the Pause motion button stretched over Home
on phones. This opens the key pages at phone, half-screen and desktop widths and checks for each of those.

Needs Playwright's Chromium (CI installs it). Skipped where it isn't installed."""

import os

import pytest
from django.core.management import call_command
from django.test import override_settings

from apps.accounts.models import User

sync_api = pytest.importorskip("playwright.sync_api")

PAGES = [
    "/",
    "/community/",
    "/funding/",
    "/funding/resources/",
    "/research/",
    "/events/",
    "/site-visit/2026/",
    "/guides/mentors/",
    "/guides/project-leaders/",
    "/profile/",
    "/manage/people/",
    "/manage/outcomes/",
]
WIDTHS = [390, 1100, 1250, 1440]

CHECKS = """() => {
  const out = [];
  const doc = document.documentElement;
  if (doc.scrollWidth - doc.clientWidth > 1) {
    const wide = [...document.querySelectorAll("body *")]
      .filter(e => e.getBoundingClientRect().right > doc.clientWidth + 1 && getComputedStyle(e).position !== "fixed")
      .slice(0, 3).map(e => e.tagName.toLowerCase() + "." + String(e.className).split(" ")[0]);
    out.push(`scrolls sideways by ${doc.scrollWidth - doc.clientWidth}px (${wide.join(", ")})`);
  }
  const menu = document.querySelector(".hdr .hn-menu");
  if (menu && innerWidth >= 1024 && getComputedStyle(menu).display !== "none" && menu.offsetParent)
    out.push("the header's Menu button shows at a width where the full menu fits");
  if (menu && getComputedStyle(menu).display !== "none" && menu.getBoundingClientRect().height > 60)
    out.push("the header's Menu button is unstyled");
  const motion = document.querySelector(".greet .motion");
  if (motion && motion.offsetParent && motion.getBoundingClientRect().height > 60)
    out.push(`the Pause motion button is ${Math.round(motion.getBoundingClientRect().height)}px tall`);
  const wrap = document.querySelector(".guide .wrap");
  const rail = wrap && wrap.querySelector(":scope > .co-rail");
  const steps = wrap && wrap.querySelector(":scope > .steps");
  if (rail && steps && getComputedStyle(rail).display !== "none") {
    const gap = steps.getBoundingClientRect().top - rail.getBoundingClientRect().top;
    if (gap > 60) out.push(`an empty band ${Math.round(gap)}px tall beside the side card`);
  }
  return out;
}"""


@pytest.mark.django_db(transaction=True)
@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_key_pages_fit_every_width(live_server, client):
    call_command("seed", "--fictional", verbosity=0)
    client.force_login(User.objects.get(username="mwills"))
    session = client.cookies["sessionid"].value
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = (
        "true"  # Playwright's sync API runs an event loop in this thread
    )
    problems = []
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # no browser installed here
            pytest.skip(f"Chromium isn't installed: {exc}")
        ctx = browser.new_context()
        ctx.add_cookies([{"name": "sessionid", "value": session, "url": live_server.url}])
        page = ctx.new_page()
        page.route("**/fonts.googleapis.com/**", lambda r: r.abort())
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 900})
            for path in PAGES:
                r = page.goto(live_server.url + path, wait_until="load")
                assert r.status == 200, f"{path} returned {r.status}"
                page.wait_for_timeout(150)
                problems += [f"{path} at {width}px: {p}" for p in page.evaluate(CHECKS)]
        browser.close()
    assert not problems, "\n".join(problems)
