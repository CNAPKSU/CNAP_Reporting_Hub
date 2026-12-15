"""The Member Hub section pages (MW 2026-11-25): Research, Community, Events, the research cores,
the Site Visit, the onboarding guides, and NeuroSync, built from design/prototypes/member-hub/ by
port_to_app.py. Each page is a template in templates/hub/pages/ with the app's Hub header; its content
is the approved prototype's, marked as sample content until it is connected to the Hub's records.
"""

from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import path
from django.utils import timezone

from apps.outcomes import funding

from . import hub

_TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "hub" / "pages"

# key -> URL path. The key is the prototype file's name and the template's name.
PAGES = {
    "research": "research/",
    "story": "research/stories/sleep-and-memory/",
    "community": "community/",
    "threads": "community/threads/",
    "thread": "community/threads/eeg-collaborator/",
    "events": "events/",
    "core-bn": "cores/behavioral-neuroscience/",
    "core-cn": "cores/cognitive-neuroscience/",
    "core-ni": "cores/neuroinformatics/",
    "sitevisit": "site-visit/",
    "sitevisit-2026": "site-visit/2026/",
    "mentor": "guides/mentors/",
    "mentee": "guides/project-leaders/",
    "mentee-profile": "guides/project-leaders/profile/",
    "neurosync": "neurosync/",
}
for _p in sorted(_TEMPLATES.glob("thread-*.html")):
    PAGES[_p.stem] = f"community/threads/{_p.stem.removeprefix('thread-')}/"
for _p in sorted(_TEMPLATES.glob("member-*.html")):
    PAGES[_p.stem] = f"community/members/{_p.stem.removeprefix('member-')}/"

# Pages about real people and events, without the "Sample content" note (MW 2026-11-26).
REAL_PAGES = {"member-jc", "member-pl", "member-hp", "sitevisit-2026"}


def url_name(key):
    return "hub_" + key.replace("-", "_")


@login_required
def page(request, key):
    ctx = hub.chrome(request)
    if key in ("mentee", "mentor"):
        # The grant-year timeline follows today's date (MW 2026-12-01)
        ctx["gy"] = hub.guide_year(timezone.localdate())
    if key == "events":
        # The Events calendar shows the Hub's real dates, the same ones as Home's (MW 2026-11-30).
        today = timezone.localdate()
        person = ctx["person"]
        ctx["cal"] = hub.calendar(person, today, funding.picked_for(person, today))
    if key == "sitevisit-2026":
        # Tags on the photographs (MW 2026-12-15): who is where, and who may tag whom
        from apps.accounts import access

        from . import phototags

        ctx["photo_tags"] = {
            "tags": phototags.tags_for_page(request.user),
            "me": {"id": request.user.person_id, "name": request.user.person.full_name},
            "admin": access.can_manage(request.user),
            "people": phototags.people_for_admin() if access.can_manage(request.user) else [],
        }
    return render(request, f"hub/pages/{key}.html", ctx)


urlpatterns = [path(p, page, {"key": k}, name=url_name(k)) for k, p in PAGES.items()]
