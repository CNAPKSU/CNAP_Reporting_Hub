"""TEMPORARY (mockup comparison, MW 2026-11-29): sign in as each sample person, follow every link the app shows,
and save each page's HTML (scripts, styles and icons removed) so it can be compared with the 102-screen mockup."""

import os
import re
import sys
from collections import Counter, deque
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
sys.path.insert(0, os.getcwd())
django.setup()

from django.core.management import call_command  # noqa: E402
from django.test import Client, override_settings  # noqa: E402

from apps.accounts.models import User  # noqa: E402

call_command("migrate", verbosity=0)
call_command("seed", "--fictional", verbosity=0)
try:
    call_command("seed_funding", verbosity=0)
except Exception as e:
    print("seed_funding:", e)

SKIP = re.compile(r"logout|export|download|\.pdf|\.xlsx|\.csv|\.ics|/static/|/media/|/ui/|switch|/calendar/inbound|mailto:|/admin/|/healthz")
OUT = Path("rendered")
USERS = {"mwills": 700, "hbailey": 120, "okafor": 160, "reyes": 90, "varga": 90, "santos": 90, "bell": 90,
         "brandt": 90, "adeyemi": 60, "chen": 90, "natarajan": 90}


def slim(html):
    html = re.sub(r"<script\b.*?</script>", "", html, flags=re.S)
    html = re.sub(r"<style\b.*?</style>", "", html, flags=re.S)
    html = re.sub(r"<svg\b.*?</svg>", "<svg/>", html, flags=re.S)
    return re.sub(r"\s+", " ", html)


with override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True, DEBUG=False):
    anon = Client()
    for url in ("/accounts/login/", "/accounts/link/", "/accounts/request-access/"):
        r = anon.get(url, follow=True)
        (OUT / "anon").mkdir(parents=True, exist_ok=True)
        (OUT / "anon" / (re.sub(r"[^A-Za-z0-9]+", "_", url.strip("/")) + ".html")).write_text(f"<!-- URL: {url} -->" + slim(r.content.decode("utf-8", "ignore")))
        print("anon", r.status_code, url)
    for username, cap in USERS.items():
        u = User.objects.filter(username=username).first()
        if not u:
            print("no user", username)
            continue
        c = Client()
        c.force_login(u)
        seen, per = set(), Counter()
        q = deque(["/", "/tasks/", "/manage/", "/history/", "/outcomes/", "/results/", "/profile/"])
        n = 0
        while q and n < cap:
            url = q.popleft().split("#")[0]
            if not url or url in seen or SKIP.search(url):
                continue
            seen.add(url)
            base = url.split("?")[0]
            per[base] += 1
            if per[base] > 3:
                continue
            try:
                r = c.get(url)
            except Exception as e:
                print(username, "ERR", url, e)
                continue
            if r.status_code != 200 or "text/html" not in r.get("Content-Type", ""):
                print(username, r.status_code, url)
                continue
            n += 1
            html = r.content.decode("utf-8", "ignore")
            name = re.sub(r"[^A-Za-z0-9]+", "_", url.strip("/")) or "home"
            d = OUT / username
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{name}.html").write_text(f"<!-- URL: {url} -->" + slim(html))
            for h in re.findall(r'href="(/[^"#]*)', html):
                h = h.replace("&amp;", "&")
                if h not in seen and not h.startswith("//"):
                    q.append(h)
        print(username, "pages:", n)
