"""Names on the Site Visit photographs (MW 2026-12-14, approved build).

A member opens a photograph, chooses "This is me", and taps where they stand. Their name then shows at that spot
and in the "In this photo" line under the photograph, linked to their member page when they have one. Only the
person can add, move, or remove their own name, so nobody is named without choosing it. Every change is in the
audit log.

Who sees the names: members, meaning active people with a current CNAP relationship, and the CNAP administrators.
Anyone else who can sign in (a former member, an outside speaker) sees the photographs without names. A person who
leaves or is archived drops off the photographs. Administrators see every name on one list, and full administrators
(not view-only ones) can take any of them off.
"""

import re
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.accounts import access
from apps.audit.models import AuditLog, record_event
from apps.outcomes.models import PhotoTag

GALLERY = "sv2026"
_DIR = settings.BASE_DIR / "static" / "hub" / "img" / GALLERY
# The photographs on the page: every full-size file in the gallery folder (sv-03-full.jpg is photo "sv-03").
PHOTOS = frozenset(
    m.group(1)
    for p in _DIR.glob("*-full.jpg")
    if (m := re.fullmatch(r"(sv-\d+)-full\.jpg", p.name))
)

# Member pages about real people (hub_pages.REAL_PAGES), matched to a person by the address the page itself
# shows. Sample member pages are fictional, so a real name never links to one.
MEMBER_PAGES = {
    "member-jc": "joshuacarr@k-state.edu",
    "member-pl": "bplakke@ksu.edu",
    "member-hp": "juliohpavon@ksu.edu",
}


def _member_links():
    """person id -> member page address, for the people who have a real member page."""
    from apps.people.models import PersonEmail

    from .hub_pages import url_name

    by_email = {e.lower(): key for key, e in MEMBER_PAGES.items()}
    rows = PersonEmail.objects.annotate(low=Lower("email")).filter(low__in=list(by_email))
    return {pe.person_id: reverse("portal:" + url_name(by_email[pe.low])) for pe in rows}


def is_member(user):
    """May see the names, and put their own on a photograph."""
    if not getattr(user, "is_authenticated", False):
        return False
    if access.can_view_admin(user):
        return True
    p = getattr(user, "person", None)
    return bool(p and p.is_active and p.archived_at is None and p.current_relationships().exists())


def _key(photo):
    return f"{GALLERY}/{photo}"


def _row(t, me, links):
    return {
        "pid": t.person_id,
        "name": t.person.full_name,
        "x": float(t.x),
        "y": float(t.y),
        "url": links.get(t.person_id, ""),
        "me": t.person_id == me,
    }


def _tags(me, photo=None):
    qs = PhotoTag.objects.filter(
        photo__startswith=GALLERY + "/", person__is_active=True, person__archived_at__isnull=True
    ).select_related("person")
    if photo:
        qs = qs.filter(photo=_key(photo))
    links = _member_links()
    out = {}
    for t in qs.order_by("photo", "x"):
        out.setdefault(t.photo.split("/", 1)[1], []).append(_row(t, me, links))
    return out


def page_context(request):
    """What the photographs page needs: every name, and where to save one. Read by static/hub/photoview.js."""
    if not is_member(request.user):
        return {"photo_names": None}  # the photographs, with no names
    me = getattr(request.user, "person", None)
    return {
        "photo_names": {
            "me": me.pk if me else None,
            "tags": _tags(me.pk if me else None),
            "save": reverse("portal:photo_tag_save"),
            "remove": reverse("portal:photo_tag_remove"),
            "csrf": get_token(request),
        }
    }


def _fraction(v):
    """A position from 0 to 1, rounded to four places, or None for anything else (text, NaN, Infinity, off the edge)."""
    try:
        d = Decimal(str(v))
        if not d.is_finite() or not Decimal(0) <= d <= Decimal(1):
            return None
        return d.quantize(Decimal("0.0001"))
    except (InvalidOperation, ValueError):
        return None


def _me_and_photo(request):
    me = getattr(request.user, "person", None)
    if not me or not is_member(request.user):
        raise PermissionDenied("Names on the photographs belong to CNAP members.")
    photo = request.POST.get("photo", "")
    if photo not in PHOTOS:
        return me, None
    return me, photo


@login_required
@require_POST
def save(request):
    """Add or move the signed-in member's own name on one photograph."""
    me, photo = _me_and_photo(request)
    x, y = _fraction(request.POST.get("x")), _fraction(request.POST.get("y"))
    if photo is None or x is None or y is None:
        return JsonResponse({"error": "That spot is not on a photograph. Try again."}, status=400)
    new = {"photo": _key(photo), "x": str(x), "y": str(y)}
    try:
        with transaction.atomic():  # the name and its audit row are saved together, or not at all
            tag = PhotoTag.objects.select_for_update().filter(photo=_key(photo), person=me).first()
            if tag:
                old = {"photo": tag.photo, "x": str(tag.x), "y": str(tag.y)}
                tag.x, tag.y = x, y
                tag.save()
                record_event(request.user, AuditLog.Action.UPDATE, tag, old=old, new=new)
            else:
                tag = PhotoTag.objects.create(photo=_key(photo), person=me, x=x, y=y)
                record_event(request.user, AuditLog.Action.CREATE, tag, new=new)
    except IntegrityError:  # two saves at the same moment: the other one won
        return JsonResponse({"error": "That did not save. Try again."}, status=409)
    return JsonResponse({"photo": photo, "tags": _tags(me.pk, photo).get(photo, [])})


@login_required
@require_POST
def remove(request):
    """Take the signed-in member's own name off one photograph."""
    me, photo = _me_and_photo(request)
    if photo is None:
        return JsonResponse({"error": "That photograph is not in the gallery."}, status=400)
    with transaction.atomic():
        tag = PhotoTag.objects.select_for_update().filter(photo=_key(photo), person=me).first()
        if tag:
            record_event(
                request.user,
                AuditLog.Action.ARCHIVE,
                tag,
                old={"photo": tag.photo, "x": str(tag.x), "y": str(tag.y)},
                reason="The person took their name off the photograph.",
            )
            tag.delete()
    return JsonResponse({"photo": photo, "tags": _tags(me.pk, photo).get(photo, [])})


@login_required
def staff_list(request):
    """Every name on the photographs, newest first, for the CNAP team (any administrator may look). Only a full
    administrator may take one off; view-only administrators change nothing, as everywhere else."""
    if not access.can_view_admin(request.user):
        raise PermissionDenied
    can_remove = access.can_manage(request.user)
    if request.method == "POST":
        pk = request.POST.get("tag", "")
        if not can_remove:
            raise PermissionDenied
        if not pk.isdigit():
            return redirect("portal:photo_tags")
        with transaction.atomic():
            tag = get_object_or_404(PhotoTag.objects.select_related("person"), pk=int(pk))
            record_event(
                request.user,
                AuditLog.Action.CORRECTION,
                tag,
                old={"photo": tag.photo, "person": tag.person.full_name},
                reason="The CNAP team took the name off the photograph.",
            )
            name = tag.person.full_name
            tag.delete()
        messages.success(request, f"{name}’s name is off the photograph.")
        return redirect("portal:photo_tags")
    from django.templatetags.static import static

    tags = list(PhotoTag.objects.select_related("person").order_by("-created_at"))
    for t in tags:
        gallery, photo = t.photo.split("/", 1)
        t.thumb = static(f"hub/img/{gallery}/{photo}.jpg")
        t.anchor = photo
    return render(
        request,
        "manage/photo_tags.html",
        {
            "tags": tags,
            "people": len({t.person_id for t in tags}),
            "can_remove": can_remove,
            "page": reverse("portal:hub_sitevisit_2026"),
        },
    )
