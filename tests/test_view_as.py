"""Admins view the site as a member, read-only and logged (MW 2026-12-01)."""

import pytest
from django.contrib.sessions.backends.db import SessionStore
from django.http import HttpResponse
from django.test import RequestFactory, override_settings

from apps.accounts import access, viewas
from apps.accounts.models import User
from apps.audit.models import AuditLog, record_event
from tests.test_nih_documents import center  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def _manager():
    return next(u for u in User.objects.all() if access.can_manage(u))


def _member():
    return next(
        u
        for u in User.objects.select_related("person").order_by("pk")
        if u.is_enabled and not u.is_staff and not u.is_superuser and not access.can_view_admin(u)
    )


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_admin_views_as_a_member_then_stops(client, center):
    admin, member = _manager(), _member()
    client.force_login(admin)

    page = client.get(f"/manage/people/{member.person_id}/").content.decode()
    assert f"View the site as {member.person.first_name}" in page

    r = client.post(f"/view-as/{member.pk}/")
    assert r.status_code == 302
    home = client.get("/").content.decode()
    assert f"You’re viewing the site as {member.person}" in home
    assert AuditLog.objects.filter(
        action=AuditLog.Action.VIEW_AS_START, actor=admin, entity_id=member.person_id
    ).exists()

    # changes are turned off: a POST is turned away and nothing is logged
    before = AuditLog.objects.count()
    r = client.post(f"/view-as/{member.pk}/")
    assert r.status_code == 302 and AuditLog.objects.count() == before

    r = client.post("/view-as/stop/")
    assert r.status_code == 302 and r.url == f"/manage/people/{member.person_id}/"
    assert "viewing the site as" not in client.get("/").content.decode()
    assert AuditLog.objects.filter(action=AuditLog.Action.VIEW_AS_STOP, actor=admin).exists()
    # still signed in as the admin
    assert client.get(f"/manage/people/{member.person_id}/").status_code == 200


def test_only_a_full_admin_and_only_for_members(client, center):
    admin, member = _manager(), _member()
    assert viewas.may_view_as(admin, member)
    assert not viewas.may_view_as(member, admin)
    assert not viewas.may_view_as(admin, admin)
    client.force_login(member)
    client.post(f"/view-as/{admin.pk}/")
    assert viewas.TARGET not in client.session
    assert not AuditLog.objects.filter(action=AuditLog.Action.VIEW_AS_START).exists()


def test_page_views_while_viewing_as_leave_nothing_behind(center):
    admin, member = _manager(), _member()
    request = RequestFactory().get("/")
    request.session = SessionStore()
    request.session[viewas.TARGET] = member.pk
    request.session[viewas.BY] = admin.pk
    request.user = admin

    def view(req):
        assert req.user == member and req.real_user == admin
        record_event(req.user, AuditLog.Action.UPDATE, "test.Write")
        return HttpResponse("ok")

    before = AuditLog.objects.count()
    assert viewas.ViewAs(view)(request).status_code == 200
    assert AuditLog.objects.count() == before
