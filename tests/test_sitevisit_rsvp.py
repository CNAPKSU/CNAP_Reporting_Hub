"""The Site Visit RSVP (MW 2026-11-15, approved build). Fictional people only."""

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import override_settings

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.outcomes.models import SiteVisitRSVP


@pytest.fixture
def center(db):
    call_command("seed", "--fictional", verbosity=0)


def _login(client, u):
    user = User.objects.get(username=u)
    client.force_login(user)
    return user


BASE = {
    "attend": "person",
    "parts": ["tue-am", "tue-eve"],
    "meals": ["lunch", "dinner"],
    "diet": "Vegetarian",
    "photo_ok": "yes",
    "parking": "drive",
    "hotel_nights": ["mon"],
    "poster": "yes",
    "poster_title": "A fictional poster",
    "poster_abstract": "Short abstract.",
    "connection": "Pilot project leader",
}


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_member_rsvps_gets_email_and_can_change_it(center, client):
    u = _login(client, "okafor")
    assert client.get("/site-visit/rsvp/").status_code == 200
    r = client.post("/site-visit/rsvp/", BASE)
    assert r.status_code == 302
    rsvp = SiteVisitRSVP.objects.get(person=u.person, year=2027)
    assert rsvp.meals == ["lunch", "dinner"] and rsvp.photo_ok is True and rsvp.parking is True
    assert (
        rsvp.hotel_nights == ["mon"]
        and rsvp.poster == "yes"
        and rsvp.poster_title == "A fictional poster"
    )
    assert len(mail.outbox) == 1 and "Vegetarian" in mail.outbox[0].body
    name, ics, kind = mail.outbox[0].attachments[0]
    assert name == "cnap-site-visit-2027.ics" and kind == "text/calendar"
    assert ics.count("BEGIN:VEVENT") == 2 and "DTSTART;TZID=America/Chicago:20270525T084000" in ics
    assert AuditLog.objects.filter(action=AuditLog.Action.CREATE, entity_id=rsvp.pk).exists()
    # change to Zoom: in-person answers are cleared, and there is still one RSVP
    client.post("/site-visit/rsvp/", BASE | {"attend": "zoom"})
    rsvp.refresh_from_db()
    assert SiteVisitRSVP.objects.filter(person=u.person).count() == 1
    assert (
        rsvp.attend == "zoom"
        and rsvp.meals == []
        and rsvp.hotel_nights == []
        and rsvp.photo_ok is None
    )
    page = client.get("/site-visit/rsvp/").content.decode()
    assert "You RSVPed" in page and "Save my changes" in page


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_long_abstract_and_missing_attendance_are_refused(center, client):
    u = _login(client, "okafor")
    page = client.post(
        "/site-visit/rsvp/", BASE | {"poster_abstract": "word " * 151}
    ).content.decode()
    assert "Please shorten the abstract" in page
    page = client.post(
        "/site-visit/rsvp/", {k: v for k, v in BASE.items() if k != "attend"}
    ).content.decode()
    assert "Please choose how you will attend" in page
    assert not SiteVisitRSVP.objects.filter(person=u.person).exists()


def test_only_administrators_see_the_rsvp_list(center, client):
    _login(client, "okafor")
    assert client.get("/site-visit/rsvps/").status_code == 403
    client.logout()
    _login(client, "mwills")
    assert client.get("/site-visit/rsvps/").status_code == 200
    csv = client.get("/site-visit/rsvps/?format=csv")
    assert csv.status_code == 200 and csv["Content-Type"] == "text/csv"


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_in_person_rsvp_answers_the_hotel_question(center, client):
    """MW 2026-12-16: "I don't need a hotel room" replaces the fine print, and someone coming in person answers it
    one way or the other, so CNAP knows who needs a room. No room is stored as no nights."""
    u = _login(client, "okafor")
    page = client.get("/site-visit/rsvp/").content.decode()
    assert "I don’t need a hotel room" in page and "Please leave both unchecked" not in page
    assert "Please select the nights you will need a hotel room." in page and "Roxana" not in page

    r = client.post("/site-visit/rsvp/", BASE | {"hotel_nights": []})
    assert r.status_code == 200 and "I don’t need a hotel room" in r.content.decode()
    assert not SiteVisitRSVP.objects.filter(person=u.person).exists()

    assert client.post("/site-visit/rsvp/", BASE | {"hotel_nights": ["none"]}).status_code == 302
    rsvp = SiteVisitRSVP.objects.get(person=u.person, year=2027)
    assert rsvp.hotel_nights == []
    page = client.get("/site-visit/rsvp/").content.decode()
    assert 'value="none" data-none checked' in page  # shown as answered when they come back

    # Zoom needs no hotel answer
    assert (
        client.post("/site-visit/rsvp/", BASE | {"attend": "zoom", "hotel_nights": []}).status_code
        == 302
    )


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_other_connection_has_a_box_to_write_in(center, client):
    """MW 2026-12-16: choosing Other for "Your connection to CNAP" asks what it is."""
    u = _login(client, "okafor")
    assert 'name="connection_other"' in client.get("/site-visit/rsvp/").content.decode()
    r = client.post("/site-visit/rsvp/", BASE | {"hotel_nights": ["none"], "connection": "Other"})
    assert r.status_code == 200 and "in the box under Other" in r.content.decode()
    assert not SiteVisitRSVP.objects.filter(person=u.person).exists()
    client.post(
        "/site-visit/rsvp/",
        BASE | {"connection": "Other", "connection_other": "  Former   pilot leader "},
    )
    rsvp = SiteVisitRSVP.objects.get(person=u.person, year=2027)
    assert rsvp.connection == "Other: Former pilot leader"
    page = client.get("/site-visit/rsvp/").content.decode()
    assert "<option selected>Other</option>" in page and 'value="Former pilot leader"' in page
    client.post("/site-visit/rsvp/", BASE | {"connection": "Mentor", "connection_other": "ignored"})
    rsvp.refresh_from_db()
    assert rsvp.connection == "Mentor"


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_in_person_rsvp_answers_the_meals_question(center, client):
    """MW 2026-12-16: "Neither" replaces "Leave both unchecked for neither", and the meals question needs an answer."""
    u = _login(client, "okafor")
    page = client.get("/site-visit/rsvp/").content.decode()
    assert "<span>Neither</span>" in page and "Leave both unchecked" not in page
    r = client.post("/site-visit/rsvp/", BASE | {"meals": []})
    assert r.status_code == 200 and "or “Neither.”" in r.content.decode()
    assert not SiteVisitRSVP.objects.filter(person=u.person).exists()
    assert client.post("/site-visit/rsvp/", BASE | {"meals": ["neither"]}).status_code == 302
    rsvp = SiteVisitRSVP.objects.get(person=u.person, year=2027)
    assert rsvp.meals == []
    assert 'value="neither" data-none checked' in client.get("/site-visit/rsvp/").content.decode()


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_a_member_can_have_their_graduate_student_register_a_poster(center, client):
    """MW 2026-12-16: "I would like my graduate student to register themselves" opens a ready email to the student
    with what the Site Visit is, the poster session's date, time and place, the deadline, and the link."""
    from urllib.parse import unquote

    u = _login(client, "okafor")
    page = client.get("/site-visit/rsvp/").content.decode()
    assert "I would like my graduate student to register themselves" in page
    mail_link = page.split('href="mailto:', 1)[1].split('"', 1)[0]
    body = unquote(mail_link.replace("&amp;", "&"))
    for words in (
        "CNAP's annual Site Visit",
        "Date: Wednesday, May 26, 2027",
        "Time: 11:30 a.m. to 12:30 p.m.",
        "Location: To come",
        "by Friday, April 23, 2027",
        "/site-visit/rsvp/",
        u.person.full_name,
    ):
        assert words in body, words
    assert client.post("/site-visit/rsvp/", BASE | {"poster": "student"}).status_code == 302
    rsvp = SiteVisitRSVP.objects.get(person=u.person, year=2027)
    assert (
        rsvp.poster == "student" and rsvp.poster_title == ""
    )  # the student registers their own poster
    assert "Their graduate student will register" in mail.outbox[-1].body
