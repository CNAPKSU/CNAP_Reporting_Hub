"""Names on the Site Visit photographs (MW 2026-12-14, approved build). Fictional people only."""

import json

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import override_settings

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.outcomes.models import PhotoTag
from apps.people.models import PersonEmail
from apps.portal import photo_views

PAGE = "/site-visit/2026/"
SAVE = "/site-visit/photos/names/save/"
REMOVE = "/site-visit/photos/names/remove/"
STAFF = "/site-visit/photos/names/"


@pytest.fixture
def center(db):
    call_command("seed", "--fictional", verbosity=0)


def _login(client, u):
    user = User.objects.get(username=u)
    client.force_login(user)
    return user


def _names(resp):
    html = resp.content.decode()
    start = html.index('<script id="pv-names" type="application/json">') + len(
        '<script id="pv-names" type="application/json">'
    )
    return json.loads(html[start : html.index("</script>", start)])


def test_the_gallery_lists_every_photograph_on_the_page():
    assert "sv-03" in photo_views.PHOTOS and "sv-65" in photo_views.PHOTOS
    assert len(photo_views.PHOTOS) == 56  # the page says 56 photographs


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_member_adds_moves_and_removes_their_own_name(center, client):
    u = _login(client, "okafor")
    r = client.post(SAVE, {"photo": "sv-03", "x": "0.25", "y": "0.5"})
    assert r.status_code == 200
    body = r.json()
    assert body["photo"] == "sv-03"
    assert body["tags"] == [
        {"pid": u.person.pk, "name": "Amara Okafor", "x": 0.25, "y": 0.5, "url": "", "me": True}
    ]
    tag = PhotoTag.objects.get(person=u.person)
    assert tag.photo == "sv2026/sv-03"
    assert AuditLog.objects.filter(action=AuditLog.Action.CREATE, entity_id=tag.pk).exists()

    # moving keeps one name per photograph
    client.post(SAVE, {"photo": "sv-03", "x": "0.6", "y": "0.4"})
    tag.refresh_from_db()
    assert PhotoTag.objects.filter(person=u.person).count() == 1 and str(tag.x) == "0.6000"
    assert AuditLog.objects.filter(action=AuditLog.Action.UPDATE, entity_id=tag.pk).exists()

    # the page carries the name for the viewer, marked as the member's own
    data = _names(client.get(PAGE))
    assert data["me"] == u.person.pk and data["tags"]["sv-03"][0]["me"] is True
    assert data["save"] == SAVE and data["remove"] == REMOVE and data["csrf"]

    r = client.post(REMOVE, {"photo": "sv-03"})
    assert r.status_code == 200 and r.json()["tags"] == []
    assert not PhotoTag.objects.exists()
    assert AuditLog.objects.filter(action=AuditLog.Action.ARCHIVE, entity_id=tag.pk).exists()


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_nobody_can_name_someone_else(center, client):
    """The views only ever act on the signed-in person: a person id in the request is ignored."""
    other = User.objects.exclude(username="okafor").filter(person__isnull=False).first()
    PhotoTag.objects.create(photo="sv2026/sv-03", person=other.person, x=0.1, y=0.1)
    me = _login(client, "okafor")
    client.post(SAVE, {"photo": "sv-03", "x": "0.5", "y": "0.5", "person": other.person.pk})
    client.post(REMOVE, {"photo": "sv-03", "person": other.person.pk})
    assert PhotoTag.objects.filter(person=other.person).count() == 1
    assert not PhotoTag.objects.filter(person=me.person).exists()
    # and another member's name is not marked as mine
    tags = _names(client.get(PAGE))["tags"]["sv-03"]
    assert [t["me"] for t in tags] == [False]


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
@pytest.mark.parametrize(
    "post",
    [
        {"photo": "sv-99", "x": "0.5", "y": "0.5"},  # not in the gallery
        {"photo": "../secrets", "x": "0.5", "y": "0.5"},
        {"photo": "sv-03", "x": "1.2", "y": "0.5"},  # off the photograph
        {"photo": "sv-03", "x": "-0.1", "y": "0.5"},
        {"photo": "sv-03", "x": "left", "y": "0.5"},
        {"photo": "sv-03", "x": "NaN", "y": "0.5"},
        {"photo": "sv-03"},
    ],
)
def test_bad_spots_are_turned_away(center, client, post):
    _login(client, "okafor")
    r = client.post(SAVE, post)
    assert r.status_code == 400 and r.json()["error"]
    assert not PhotoTag.objects.exists()


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_signed_out_and_get_requests_change_nothing(center, client):
    r = client.post(SAVE, {"photo": "sv-03", "x": "0.5", "y": "0.5"})
    assert r.status_code == 302
    _login(client, "okafor")
    assert client.get(SAVE).status_code == 405
    assert not PhotoTag.objects.exists()


def test_the_database_keeps_one_name_per_person_per_photograph_and_inside_it(center):
    p = User.objects.get(username="okafor").person
    PhotoTag.objects.create(photo="sv2026/sv-03", person=p, x=0.5, y=0.5)
    with pytest.raises(IntegrityError), transaction.atomic():
        PhotoTag.objects.create(photo="sv2026/sv-03", person=p, x=0.2, y=0.2)
    with pytest.raises(IntegrityError), transaction.atomic():
        PhotoTag.objects.create(photo="sv2026/sv-04", person=p, x=2, y=0.2)


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_a_name_links_to_a_real_member_page_only(center, client):
    """Only the three real member pages link, matched by the address on the page, in any letter case."""
    u = _login(client, "okafor")
    PersonEmail.objects.filter(person=u.person).update(is_primary=False)
    PersonEmail.objects.create(person=u.person, email="JoshuaCarr@K-State.edu", is_primary=False)
    r = client.post(SAVE, {"photo": "sv-05", "x": "0.5", "y": "0.5"})
    assert r.json()["tags"][0]["url"] == "/community/members/jc/"


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_staff_see_every_name_and_can_take_one_off(center, client):
    member = User.objects.get(username="okafor").person
    tag = PhotoTag.objects.create(photo="sv2026/sv-07", person=member, x=0.3, y=0.3)
    _login(client, "okafor")
    assert client.get(STAFF).status_code == 403  # members can't see the list
    assert client.post(STAFF, {"tag": tag.pk}).status_code == 403
    _login(client, "mwills")  # the fictional Administrator
    page = client.get(STAFF)
    assert page.status_code == 200
    html = page.content.decode()
    assert "Amara Okafor" in html and "/site-visit/2026/#sv-07" in html
    r = client.post(STAFF, {"tag": tag.pk})
    assert r.status_code == 302 and not PhotoTag.objects.exists()
    assert AuditLog.objects.filter(action=AuditLog.Action.CORRECTION, entity_id=tag.pk).exists()


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_the_page_invites_members_and_loads_the_names(center, client):
    _login(client, "okafor")
    html = client.get(PAGE).content.decode()
    assert "This is me" in html and 'id="pv-names"' in html
    assert html.index('id="pv-names"') < html.index("hub/photoview.js")


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_someone_signed_in_but_not_a_member_sees_no_names_and_cannot_add_one(center, client):
    """A person with no current CNAP relationship (a former member, an outside speaker) can sign in and see the
    photographs, but not the names, and cannot add their own (independent review, 2026-12-14)."""
    PhotoTag.objects.create(
        photo="sv2026/sv-03", person=User.objects.get(username="okafor").person, x=0.5, y=0.5
    )
    outsider = User.objects.create_user("pt-outsider", "pt-outsider@example.org", "x")
    assert not outsider.person.current_relationships().exists()
    client.force_login(outsider)
    html = client.get(PAGE).content.decode()
    assert 'id="pv-names"' not in html and "Amara Okafor" not in html and "This is me" not in html
    assert client.post(SAVE, {"photo": "sv-05", "x": "0.5", "y": "0.5"}).status_code == 403
    assert client.post(REMOVE, {"photo": "sv-03"}).status_code == 403
    assert PhotoTag.objects.count() == 1


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_names_of_people_who_left_drop_off(center, client):
    from django.utils import timezone

    gone = User.objects.exclude(username__in=["okafor", "mwills"]).first().person
    PhotoTag.objects.create(photo="sv2026/sv-03", person=gone, x=0.2, y=0.5)
    _login(client, "okafor")
    assert _names(client.get(PAGE))["tags"]["sv-03"][0]["name"] == gone.full_name
    gone.archived_at = timezone.now()
    gone.save()
    assert "sv-03" not in _names(client.get(PAGE))["tags"]


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_view_only_administrators_see_the_list_but_cannot_take_names_off(center, client):
    tag = PhotoTag.objects.create(
        photo="sv2026/sv-07", person=User.objects.get(username="okafor").person, x=0.3, y=0.3
    )
    _login(client, "hbailey")  # Center Leadership: views the administrator screens only
    page = client.get(STAFF)
    assert page.status_code == 200 and "Amara Okafor" in page.content.decode()
    assert "Take off</button>" not in page.content.decode()
    assert client.post(STAFF, {"tag": tag.pk}).status_code == 403
    assert PhotoTag.objects.filter(pk=tag.pk).exists()
    _login(client, "mwills")
    assert client.post(STAFF, {"tag": "abc"}).status_code == 302  # not a 500
    assert PhotoTag.objects.filter(pk=tag.pk).exists()
