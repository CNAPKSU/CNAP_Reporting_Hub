"""TEMPORARY (mockup comparison, MW 2026-11-29): the pages the link crawl can't reach on its own."""

import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
sys.path.insert(0, os.getcwd())
django.setup()

from django.core.management import call_command  # noqa: E402
from django.test import Client, override_settings  # noqa: E402

from apps.accounts.models import User  # noqa: E402

call_command("migrate", verbosity=0)
call_command("seed", "--fictional", verbosity=0)
call_command("import_aggregates", verbosity=0)  # the Year 6-9 averages, as the mockup had them
try:
    call_command("seed_funding", verbosity=0)
except Exception as e:
    print("seed_funding:", e)

from apps.forms_engine.models import FormDefinition  # noqa: E402
from apps.reporting.models import Assignment, ReportingPeriod  # noqa: E402

OUT = Path("rendered3")


def slim(html):
    html = re.sub(r"<script\b.*?</script>", "", html, flags=re.S)
    html = re.sub(r"<style\b.*?</style>", "", html, flags=re.S)
    html = re.sub(r"<svg\b.*?</svg>", "<svg/>", html, flags=re.S)
    return re.sub(r"\s+", " ", html)


urls = {"mwills": [], "okafor": [], "reyes": [], "hbailey": []}
for t in ("talks", "counts", "reminders", "rppr", "sitevisit", "pubs", "grants"):
    urls["mwills"].append(f"/manage/outcomes/?tab={t}")
urls["mwills"] += ["/manage/outcomes/dashboard/talks/", "/manage/outcomes/dashboard/pubs/", "/manage/outcomes/dashboard/grants/"]
for p in ReportingPeriod.objects.exclude(status="draft"):
    lab = quote(p.short_label)
    urls["mwills"].append(f"/manage/results/?period={lab}")
    for fd in FormDefinition.objects.all():
        urls["mwills"].append(f"/manage/results/{lab}/{fd.code}/")
for p in ReportingPeriod.objects.all():
    urls["mwills"] += [f"/manage/periods/{p.pk}/launch/", f"/manage/periods/{p.pk}/emails/", f"/manage/dashboard/?period={quote(p.short_label)}"]
for k in range(1, 15):
    urls["okafor"] += [f"/outcomes/pub/{k}/", f"/outcomes/grant/{k}/", f"/outcomes/presentations/{k}/", f"/outcomes/nudge/{k}/"]
try:
    from apps.outcomes.models import GrantNudge, GrantProposal

    g = GrantProposal.objects.filter(status="planned").first()
    if g:
        okp = User.objects.get(username="okafor").person
        n = GrantNudge.objects.create(grant=g, person=okp)
        urls["okafor"].append(f"/outcomes/nudge/{n.pk}/")
except Exception as e:
    print("nudge:", e)
for a in Assignment.objects.filter(person__user__username="reyes"):
    urls["reyes"].append(f"/tasks/current-pending/{a.pk}/")
for who in ("chen", "adeyemi", "natarajan", "okafor", "brandt", "bell", "santos", "varga", "reyes"):
    urls.setdefault(who, [])
    for a in Assignment.objects.filter(person__user__username=who):
        urls[who] += [f"/tasks/{a.pk}/", f"/tasks/{a.pk}/preview/"]
urls["okafor"] += ["/results/", "/results/?view=products"] + [f"/results/?period={quote(p.short_label)}" for p in ReportingPeriod.objects.all()]
urls["mwills"] += ["/manage/results/", "/results/"]
urls["hbailey"] += ["/manage/", "/manage/people/1/", "/manage/dashboard/", "/manage/results/"]

with override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True, DEBUG=False):
    for username, lst in urls.items():
        c = Client()
        c.force_login(User.objects.get(username=username))
        n = 0
        for url in dict.fromkeys(lst):
            try:
                r = c.get(url)
            except Exception as e:
                print(username, "ERR", url, e)
                continue
            if r.status_code != 200:
                continue
            n += 1
            name = re.sub(r"[^A-Za-z0-9]+", "_", url.strip("/")) or "home"
            d = OUT / username
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{name}.html").write_text(f"<!-- URL: {url} -->" + slim(r.content.decode("utf-8", "ignore")))
        print(username, "pages:", n)
