"""One People list with filters that combine, a Sign-in column, "Active CNAP member" wording, and turning off
sign-in after a membership ends (MW 2026-12-16)."""

import datetime as dt

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts import signin
from apps.accounts.models import SignInLink
from apps.people import services
from apps.people.models import Person

from .conftest import make_person, make_user, relate


@pytest.fixture
def admin(reference):
    return make_user(
        make_person("Morgan", "Wills"), username="mw", role=reference["roles"]["administrator"]
    )


@pytest.fixture
def people(reference):
    member = reference["types"]["cnap_member"]
    a = make_person("Ada", "Inside")
    relate(a, member)
    make_user(a, username="ada")
    b = make_person("Bo", "Outside")
    b.institution = "University of Kansas"
    b.save()
    relate(b, member)
    c = make_person("Cy", "Former")
    relate(c, member, start=dt.date(2025, 1, 1), end=dt.date(2026, 1, 1))
    u = make_user(c, username="cy")
    u.is_enabled = False
    u.save()
    d = make_person("Di", "Never")
    return a, b, c, d


def _names(client, **params):
    html = client.get(reverse("manage:people"), params).content.decode()
    return {n for n in ("Ada", "Bo", "Cy", "Di") if f"{n} " in html}


def test_filters_combine(client, admin, people):
    client.force_login(admin)
    assert _names(client, member="active") == {"Ada", "Bo"}
    assert _names(client, member="former") == {"Cy"}
    assert _names(client, member="never") >= {"Di"} and "Ada" not in _names(client, member="never")
    assert _names(client, member="active", inst="outside") == {"Bo"}
    assert _names(client, member="active", inst="kstate") == {"Ada"}
    assert _names(client, signin="off") == {"Cy"}
    assert "Ada" in _names(client, signin="on") and "Bo" not in _names(client, signin="on")
    assert "Bo" in _names(client, signin="none")
    # the old single "Show" link still works
    assert _names(client, show="roster") == {"Ada", "Bo"}


def test_list_shows_membership_and_sign_in(client, admin, people):
    client.force_login(admin)
    html = client.get(reverse("manage:people")).content.decode()
    assert "Active CNAP member?" in html and ">Sign-in<" in html
    assert "Former member, until Jan 1, 2026" in html
    assert "Turned off" in html and "No account yet" in html


def test_ending_membership_offers_to_turn_off_sign_in(client, admin, people):
    a = people[0]
    client.force_login(admin)
    r = client.post(reverse("manage:person_roster", args=[a.pk]), {"action": "remove"})
    assert r.status_code == 302 and r.url.endswith("?ended=1")
    page = client.get(r.url).content.decode()
    assert "Membership ended." in page and "Not an active CNAP member" in page
    assert not services.is_on_roster(Person.objects.get(pk=a.pk))
    # records, user and sign-in are untouched until the admin chooses
    assert Person.objects.get(pk=a.pk).user.is_enabled


def test_turning_off_cancels_unused_links_and_blocks_old_ones(client, admin, people):
    a = people[0]
    token_url = signin.make_link(a, "ada@example.org")
    token = token_url.rstrip("/").rsplit("/", 1)[-1]
    client.force_login(admin)
    client.post(reverse("manage:person_account", args=[a.pk]), {"enable": "0"})
    assert not SignInLink.objects.filter(
        person=a, used_at__isnull=True, expires_at__gt=timezone.now()
    ).exists()
    # even a link that somehow survived can't be used once sign-in is off
    link = SignInLink.objects.filter(person=a).first()
    link.expires_at = timezone.now() + dt.timedelta(days=1)
    link.save()
    assert signin.use_link(token) is None
