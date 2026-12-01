"""View the site as a member (MW 2026-12-01).

A full Administrator can browse the site as any enabled member who is not an administrator, to check what that
person sees. Nobody's password changes, and the admin stays signed in as themselves underneath.

It is read-only, two ways over:
- any request that would change something (POST, PUT, PATCH, DELETE) is turned away, except "Stop viewing as";
- every page view runs inside a database transaction that is always rolled back, so even a page that saves
  something when it opens leaves nothing behind.

Each start and stop goes in the audit log, on the member's record.
"""

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from apps.accounts import access
from apps.accounts.models import User
from apps.audit.models import AuditLog, record_event

TARGET = "view_as_user"
BY = "view_as_by"
SAFE = ("GET", "HEAD", "OPTIONS")


def may_view_as(admin, target):
    """Only a full Administrator, and only for an enabled member who is not an administrator or staff."""
    return (
        access.can_manage(admin)
        and target.pk != admin.pk
        and target.is_enabled
        and target.is_active
        and not target.is_staff
        and not target.is_superuser
        and not access.can_view_admin(target)
    )


def start(request, user_pk):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    admin = request.user
    target = get_object_or_404(User.objects.select_related("person"), pk=user_pk)
    if getattr(request, "real_user", None) is not None or not may_view_as(admin, target):
        messages.error(request, "You can’t view the site as this person.")
        return redirect(request.META.get("HTTP_REFERER") or "manage:people")
    request.session[TARGET] = target.pk
    request.session[BY] = admin.pk
    request.session["view_as_back"] = reverse("manage:person", args=[target.person_id])
    record_event(admin, AuditLog.Action.VIEW_AS_START, target.person)
    return redirect("home")


def stop(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    real = getattr(request, "real_user", None) or request.user
    target_pk = request.session.pop(TARGET, None)
    request.session.pop(BY, None)
    back = request.session.pop("view_as_back", "")
    if target_pk:
        target = User.objects.select_related("person").filter(pk=target_pk).first()
        if target is not None:
            record_event(real, AuditLog.Action.VIEW_AS_STOP, target.person)
    if back and url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}):
        return redirect(back)
    return redirect("manage:people")


class ViewAs:
    """Swaps request.user for the member being viewed, and keeps everything read-only while it does."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        target_pk = request.session.get(TARGET) if hasattr(request, "session") else None
        if not target_pk:
            return self.get_response(request)
        real = request.user
        target = User.objects.select_related("person").filter(pk=target_pk).first()
        if (
            not getattr(real, "is_authenticated", False)
            or request.session.get(BY) != real.pk
            or target is None
            or not may_view_as(real, target)
        ):
            # signed out, someone else, or the rights changed: end it quietly
            for k in (TARGET, BY, "view_as_back"):
                request.session.pop(k, None)
            return self.get_response(request)
        if request.path == reverse("view_as_stop"):
            request.real_user = real
            return self.get_response(request)
        if request.method not in SAFE:
            messages.warning(
                request,
                f"You’re viewing the site as {target.person}, so changes are turned off. "
                "Stop viewing as them to make changes.",
            )
            back = request.META.get("HTTP_REFERER", "")
            if not url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}):
                back = reverse("home")
            return redirect(back)
        request.real_user = real
        request.viewing_as = target
        request.user = target
        with transaction.atomic():
            response = self.get_response(request)
            if hasattr(response, "render") and not getattr(response, "is_rendered", True):
                response.render()
            transaction.set_rollback(True)
        return response
