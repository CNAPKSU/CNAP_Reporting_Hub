"""Tags on the Site Visit photographs (MW 2026-12-15).

- Anyone signed in can mark where they are in a photograph, move their mark, or remove it.
- A full Administrator can also tag, move or remove anyone.
- Tags show at once, with no approval, and only on pages that need a sign-in.
- Every tag added, moved or removed goes in the tagged person's audit log.
"""

import functools
import re

from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles import finders
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from apps.accounts import access
from apps.audit.models import AuditLog, record_event
from apps.outcomes.models import PhotoTag
from apps.people.models import Person

PHOTO_RE = re.compile(r"^sv2026/sv-\d{2}$")


def photo_exists(photo):
    return bool(PHOTO_RE.match(photo or "")) and bool(finders.find(f"hub/img/{photo}.jpg"))


def _bare(name):
    """A name for matching: no "Dr.", no extra spaces, any case."""
    import re

    return re.sub(
        r"\s+", " ", re.sub(r"^(Dr\.?|Prof\.?)\s+", "", (name or "").strip(), flags=re.I)
    ).lower()


@functools.lru_cache(maxsize=1)
def member_pages():
    """Each Community profile page, by the bare name in its title: {"bethany plakke": "/community/members/pl/"}."""
    import re

    from django.conf import settings
    from django.urls import NoReverseMatch, reverse

    from .hub_pages import PAGES, url_name

    out = {}
    for key in PAGES:
        if not key.startswith("member-"):
            continue
        for d in settings.TEMPLATES[0]["DIRS"]:
            path = d / "hub" / "pages" / f"{key}.html"
            if path.exists():
                m = re.search(r"<title>(.*?)\s*·", path.read_text())
                if m:
                    try:
                        out[_bare(m.group(1))] = reverse(f"portal:{url_name(key)}")
                    except NoReverseMatch:
                        pass
                break
    return out


def tags_for_page(user):
    """Every tag, by photograph, for the gallery page's script. A name opens the person's Community profile when they
    have one, for everyone (MW 2026-12-16); otherwise administrators get the person's page in Administration."""
    from django.urls import reverse

    me = user.person_id
    admin = access.can_view_admin(user)
    profiles = member_pages()
    out = {}
    for t in PhotoTag.objects.select_related("person").order_by("photo", "x"):
        profile = profiles.get(_bare(t.person.full_name), "")
        url, kind = (
            (profile, "profile")
            if profile
            else ((reverse("manage:person", args=[t.person_id]), "admin") if admin else ("", ""))
        )
        out.setdefault(t.photo, []).append(
            {
                "id": t.person_id,
                "name": t.person.full_name,
                "x": round(t.x, 4),
                "y": round(t.y, 4),
                "mine": t.person_id == me,
                "url": url,
                "kind": kind,
            }
        )
    return out


def people_for_admin():
    """Everyone an Administrator might tag: active people, by name."""
    return [
        {"id": p.pk, "name": p.full_name}
        for p in Person.objects.filter(is_active=True, archived_at__isnull=True).order_by(
            "last_name", "first_name"
        )
    ]


def _fraction(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if 0 <= f <= 1 else None


def _target(request):
    """The person to tag or untag: yourself, or anyone when you're a full Administrator."""
    pid = request.POST.get("person")
    if not pid or str(pid) == str(request.user.person_id):
        return request.user.person, None
    if not access.can_manage(request.user):
        return None, ("You can tag only yourself.", 403)
    p = Person.objects.filter(pk=pid, is_active=True, archived_at__isnull=True).first()
    if p is None:
        return None, ("That person isn’t in the Hub.", 400)
    return p, None


def _refuse(text, status):
    return JsonResponse({"ok": False, "error": text}, status=status)


@login_required
@require_POST
def tag(request):
    photo = request.POST.get("photo", "")
    if not photo_exists(photo):
        return _refuse("That photograph isn’t in the gallery.", 400)
    x, y = _fraction(request.POST.get("x")), _fraction(request.POST.get("y"))
    if x is None or y is None:
        return _refuse("Click on the photograph to place the tag.", 400)
    person, err = _target(request)
    if err:
        return _refuse(*err)
    t, created = PhotoTag.objects.update_or_create(
        photo=photo, person=person, defaults={"x": x, "y": y, "created_by": request.user}
    )
    record_event(
        request.user,
        AuditLog.Action.UPDATE,
        person,
        new={"photo_tag": photo, "photo_tag_change": "added" if created else "moved"},
    )
    return JsonResponse({"ok": True, "tags": tags_for_page(request.user).get(photo, [])})


@login_required
@require_POST
def untag(request):
    photo = request.POST.get("photo", "")
    person, err = _target(request)
    if err:
        return _refuse(*err)
    deleted, _ = PhotoTag.objects.filter(photo=photo, person=person).delete()
    if deleted:
        record_event(
            request.user,
            AuditLog.Action.UPDATE,
            person,
            new={"photo_tag": photo, "photo_tag_change": "removed"},
        )
    return JsonResponse({"ok": True, "tags": tags_for_page(request.user).get(photo, [])})
