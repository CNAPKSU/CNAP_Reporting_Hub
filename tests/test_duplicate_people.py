"""Possible duplicate people on the data-quality page (MW 2026-12-01)."""

import pytest

from apps.admin_center import quality
from apps.people.models import Person, PersonEmail

pytestmark = pytest.mark.django_db


def _p(first, last, *emails):
    p = Person.objects.create(first_name=first, last_name=last, institution="K-State")
    for i, e in enumerate(emails):
        PersonEmail.objects.create(person=p, email=e, is_primary=i == 0)
    return p


def _pairs():
    return {(a.pk, b.pk, why.split(" (")[0]) for a, b, why in quality.possible_duplicates()}


def test_same_name_ignoring_case_spaces_and_accents():
    a = _p("José", "García")
    b = _p(" jose ", "garcia")
    assert (b.pk, a.pk, "same name") in _pairs()


def test_similar_first_name_same_last_name():
    a = _p("Bethany", "Plakke")
    b = _p("Beth", "Plakke")
    assert (b.pk, a.pk, "similar first name, same last name") in _pairs()


def test_same_email_user_name_at_two_domains():
    a = _p("Morgan", "Wills", "mkwills@ksu.edu")
    b = _p("M.", "Wills-Smith", "mkwills@k-state.edu")
    assert (b.pk, a.pk, "same email user name") in _pairs()


def test_gmail_dots_and_tags():
    a = _p("Ann", "Lee", "ann.lee@gmail.com")
    b = _p("Annie", "Smith", "annlee+cnap@gmail.com")
    assert (b.pk, a.pk, "same email user name") in _pairs()


def test_different_people_are_not_flagged():
    _p("Morgan", "Wills", "mkwills@ksu.edu")
    _p("Test", "Test", "morgkwills@gmail.com")
    _p("Al", "Smith")
    _p("Alexandra", "Jones")
    assert _pairs() == set()


def test_shows_on_the_data_quality_page():
    _p("Bethany", "Plakke")
    _p("Beth", "Plakke")
    check = next(c for c in quality.run() if c["code"] == "duplicate_names")
    assert len(check["rows"]) == 1 and "Beth Plakke and Bethany Plakke" in check["rows"][0][2]
