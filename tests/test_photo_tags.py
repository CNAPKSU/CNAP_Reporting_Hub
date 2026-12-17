"""Tags on the Site Visit photographs (MW 2026-12-15): members tag only themselves, full Administrators tag
anyone, tags show at once to people signed in, and anyone can remove their own."""

import json

import pytest
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.outcomes.models import PhotoTag

from .conftest import make_person, make_user

PHOTO = "sv2026/sv-03"


@pytest.fixture
def member(reference):
    return make_user(make_person("Avery", "Sample"), username="avery")


@pytest.fixture
def other(reference):
    return make_user(make_person("Blake", "Other"), username="blake")


@pytest.fixture
def evaluator(reference):
    u = make_user(
        make_person("Morgan", "Wills"), username="mw", role=reference["roles"]["administrator"]
    )
    u.user_permissions.add(Permission.objects.get(codename="manage_center"))
    return u


@pytest.fixture
def viewer(reference):
    return make_user(
        make_person("Heather", "Bailey"),
        username="hb",
        role=reference["roles"]["center_leadership"],
    )


def tag(client, **data):
    return client.post(
        reverse("portal:photo_tag"), {"photo": PHOTO, "x": "0.4", "y": "0.5", **data}
    )


def untag(client, **data):
    return client.post(reverse("portal:photo_untag"), {"photo": PHOTO, **data})


def test_a_member_tags_moves_and_removes_themselves(client, member):
    client.force_login(member)
    r = tag(client)
    assert r.status_code == 200 and r.json()["tags"] == [
        {
            "id": member.person_id,
            "name": "Avery Sample",
            "x": 0.4,
            "y": 0.5,
            "mine": True,
            "url": "",
        }
    ]
    tag(client, x="0.7", y="0.2")  # move, not a second tag
    t = PhotoTag.objects.get()
    assert (t.x, t.y, t.person_id) == (0.7, 0.2, member.person_id)
    assert untag(client).json()["tags"] == [] and not PhotoTag.objects.exists()
    changes = list(
        AuditLog.objects.filter(entity_id=member.person_id)
        .exclude(new_value__photo_tag_change=None)
        .order_by("pk")
        .values_list("new_value__photo_tag_change", flat=True)
    )
    assert changes == ["added", "moved", "removed"]


def test_members_cannot_tag_or_untag_anyone_else(client, member, other):
    client.force_login(other)
    tag(client)
    client.force_login(member)
    r = tag(client, person=other.person_id, x="0.1")
    assert r.status_code == 403 and r.json()["error"] == "You can tag only yourself."
    assert untag(client, person=other.person_id).status_code == 403
    assert PhotoTag.objects.get().x == 0.4


def test_full_administrators_tag_and_remove_anyone(client, evaluator, member):
    client.force_login(evaluator)
    r = tag(client, person=member.person_id)
    assert r.status_code == 200 and r.json()["tags"][0]["id"] == member.person_id
    assert PhotoTag.objects.get().created_by == evaluator
    assert untag(client, person=member.person_id).json()["tags"] == []


def test_view_only_administrators_tag_only_themselves(client, viewer, member):
    client.force_login(viewer)
    assert tag(client, person=member.person_id).status_code == 403
    assert tag(client).status_code == 200


@pytest.mark.parametrize(
    "data",
    [
        {"photo": "sv2026/sv-99"},  # not in the gallery
        {"photo": "../../etc/passwd"},
        {"x": "1.5"},
        {"y": "-0.1"},
        {"x": "left"},
    ],
)
def test_bad_photos_and_spots_are_refused(client, member, data):
    client.force_login(member)
    assert tag(client, **data).status_code == 400 and not PhotoTag.objects.exists()


def test_signed_out_people_see_and_change_nothing(client, member):
    assert tag(client).status_code == 302
    assert client.get(reverse("portal:hub_sitevisit_2026")).status_code == 302


def test_gallery_page_carries_tags_and_admin_tools_only_for_admins(
    client, member, evaluator, other
):
    client.force_login(other)
    tag(client)
    client.force_login(member)
    html = client.get(reverse("portal:hub_sitevisit_2026")).content.decode()
    data = json.loads(
        html.split('id="photo-tags" type="application/json">')[1].split("</script>")[0]
    )
    assert (
        data["tags"][PHOTO][0]["name"] == "Blake Other" and data["tags"][PHOTO][0]["mine"] is False
    )
    assert data["admin"] is False and data["people"] == []
    assert "hub/phototags" in html and reverse("portal:photo_tag") in html

    client.force_login(evaluator)
    html = client.get(reverse("portal:hub_sitevisit_2026")).content.decode()
    data = json.loads(
        html.split('id="photo-tags" type="application/json">')[1].split("</script>")[0]
    )
    assert (
        data["admin"] is True and {"id": member.person_id, "name": "Avery Sample"} in data["people"]
    )


def test_profile_lists_the_photos_you_are_in(client, member):
    client.force_login(member)
    assert "Photos you’re in" not in client.get(reverse("portal:profile")).content.decode()
    tag(client)
    html = client.get(reverse("portal:profile")).content.decode()
    assert "Photos you’re in" in html and "#photo-sv-03" in html and "sv2026/sv-03" in html


def test_names_without_a_profile_page_carry_no_link_for_anyone(client, evaluator, member):
    """MW 2026-12-16: no automatic profile pages. A name without a Community profile carries no link, for members
    and administrators alike; the page shows "Profile page not built yet." when it's clicked."""
    client.force_login(member)
    assert tag(client).json()["tags"][0]["url"] == ""
    client.force_login(evaluator)
    html = client.get(reverse("portal:hub_sitevisit_2026")).content.decode()
    data = json.loads(
        html.split('id="photo-tags" type="application/json">')[1].split("</script>")[0]
    )
    assert data["tags"][PHOTO][0]["url"] == ""
    from pathlib import Path

    from django.conf import settings

    js = (Path(settings.BASE_DIR) / "static/hub/phototags.js").read_text()
    assert "Profile page not built yet." in js


def test_names_open_the_community_profile_when_there_is_one(client, member):
    """MW 2026-12-16: a tagged person with a Community profile page links there, for everyone."""
    from .conftest import make_person, make_user

    bp = make_user(make_person("Bethany", "Plakke"), username="bplakke")
    client.force_login(bp)
    data = tag(client).json()["tags"][0]
    assert data["url"] == reverse("portal:hub_member_pl")
    client.force_login(member)  # another member sees the same link
    html = client.get(reverse("portal:hub_sitevisit_2026")).content.decode()
    tags = json.loads(
        html.split('id="photo-tags" type="application/json">')[1].split("</script>")[0]
    )
    assert tags["tags"][PHOTO][0]["url"] == reverse("portal:hub_member_pl")
