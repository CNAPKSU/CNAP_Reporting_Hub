"""Earlier feedback pages (MW 2026-12-01). Members see approved themes; admins also see the source of each
session, the verbatim comments, sessions still to check, and can approve drafted themes."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts import access
from apps.audit.models import record_event

from .models import PastFeedbackSession
from .past_feedback import GROUPS, view_model


@login_required
def earlier_feedback(request, group):
    if group not in GROUPS:
        raise Http404
    admin = access.can_view_admin(request.user)
    if request.method == "POST":
        if not admin:
            raise PermissionDenied
        sess = get_object_or_404(PastFeedbackSession, pk=request.POST.get("session"), group=group)
        sess.approved_at = timezone.now()
        sess.approved_by = request.user
        sess.save(update_fields=["approved_at", "approved_by", "updated_at"])
        record_event(request.user, "status_change", sess, new="themes approved")
        return redirect(request.get_full_path())
    g = request.GET
    ctx = view_model(
        group,
        admin=admin,
        year=g.get("year") or None,
        topic=g.get("topic") or None,
        show=g.get("show") or None,
        order=g.get("order") or "new",
        check=g.get("check") == "1",
    )
    ctx.update(
        group=group,
        group_name=GROUPS[group]["name"],
        admin=admin,
        f={k: g.get(k, "") for k in ("year", "topic", "show", "order", "check")},
    )
    return render(request, "analytics/earlier_feedback.html", ctx)
