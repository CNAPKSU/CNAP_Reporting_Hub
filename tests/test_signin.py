"""Emailed sign-in links, codes for confidential forms, password throttling, period e-mails (Milestone 9)."""

import re
from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.accounts import signin
from apps.accounts.models import SignInLink, User
from apps.people.models import Person, PersonEmail
from apps.reporting.models import Assignment, PeriodEmail, ReportingPeriod
from apps.reporting.services import assignments as asg
from apps.reporting.services import emails


@pytest.fixture
def center(db, settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.SITE_URL = "http://testserver"
    call_command("seed", "--fictional", verbosity=0)
    p = ReportingPeriod.objects.get(status="open")
    asg.generate(p)
    return p


def link_from(msg):
    return re.search(r"http://testserver(/accounts/link/[^\s?]+/)(\?next=\S+)?", msg.body)


def outside_person():
    p = Person.objects.create(
        first_name="Ada", last_name="Outside", institution="Example University"
    )
    PersonEmail.objects.create(person=p, email="ada@example.org", is_primary=True)
    return p


def test_request_sends_link_only_to_people_on_file(client, center):
    p = outside_person()
    r = client.post("/accounts/link/", {"email": "ADA@example.org"})
    assert "is on file with the Center" in r.content.decode()
    assert len(mail.outbox) == 1 and link_from(mail.outbox[0])
    # unknown address: same page, nothing sent
    r = client.post("/accounts/link/", {"email": "nobody@example.org"})
    assert "is on file with the Center" in r.content.decode() and len(mail.outbox) == 1
    assert SignInLink.objects.filter(person=p).count() == 1


def test_administrators_never_get_links_but_are_told_why(client, center):
    admin = User.objects.get(username="mwills")
    r = client.post("/accounts/link/", {"email": admin.person.primary_email})
    assert "is on file with the Center" in r.content.decode()  # the page says the same as ever
    assert len(mail.outbox) == 1
    msg = mail.outbox[0]
    assert msg.to == [admin.person.primary_email] and not link_from(msg)
    assert "username and password" in msg.body and "Your username is mwills." in msg.body
    assert "/accounts/login/" in msg.body
    assert not SignInLink.objects.filter(person=admin.person).exists()


def test_refusal_emails_are_limited(client, center):
    admin = User.objects.get(username="mwills")
    for _ in range(signin.LINKS_PER_HOUR + 2):
        client.post("/accounts/link/", {"email": admin.person.primary_email})
    assert len(mail.outbox) == signin.LINKS_PER_HOUR


def test_someone_turned_off_is_told_whom_to_ask(client, center, settings):
    settings.EVALUATOR_EMAIL = "evaluator@example.edu"
    p = outside_person()
    p.is_active = False
    p.save()
    client.post("/accounts/link/", {"email": "ada@example.org"})
    assert len(mail.outbox) == 1 and not link_from(mail.outbox[0])
    assert "turned off" in mail.outbox[0].body and "evaluator@example.edu" in mail.outbox[0].body


def test_unknown_addresses_still_get_nothing(client, center):
    client.post("/accounts/link/", {"email": "stranger@example.org"})
    assert len(mail.outbox) == 0


def test_a_failed_send_is_logged(client, center, monkeypatch, caplog):
    def boom(**kw):
        raise OSError("mail server refused")

    monkeypatch.setattr(signin, "send_mail", boom)
    outside_person()
    with caplog.at_level("ERROR", logger="apps.accounts.signin"):
        client.post("/accounts/link/", {"email": "ada@example.org"})
    assert "could not be sent to ada@example.org" in caplog.text


def test_link_is_single_use_and_scanner_safe(client, center):
    p = outside_person()
    client.post("/accounts/link/", {"email": "ada@example.org"})
    path = link_from(mail.outbox[0]).group(1)
    # a mail scanner opening the link doesn't use it up
    r = client.get(path)
    assert "Signing in as" in r.content.decode()
    assert not SignInLink.objects.get(person=p).used_at
    r = client.post(path)
    assert r.status_code == 302 and r["Location"] == "/tasks/"
    u = User.objects.get(person=p)  # account created on first sign-in
    assert not u.has_usable_password() and client.session["signed_in_by_link"]
    client.logout()
    r = client.post(path)
    assert "already been used or has expired" in r.content.decode()
    assert "_auth_user_id" not in client.session


def test_expired_link_and_unsafe_next(client, center):
    p = outside_person()
    url = signin.make_link(p, "ada@example.org", next_path="https://evil.example.com/")
    path = url.replace("http://testserver", "").split("?")[0]
    r = client.post(path, {"next": "https://evil.example.com/"})
    assert r["Location"] == "/tasks/"
    client.logout()
    url = signin.make_link(p, "ada@example.org")
    SignInLink.objects.filter(used_at__isnull=True).update(
        expires_at=timezone.now() - timedelta(minutes=1)
    )
    r = client.post(url.replace("http://testserver", ""))
    assert "already been used or has expired" in r.content.decode()


def test_link_requests_are_throttled(client, center):
    outside_person()
    for _ in range(5):
        client.post("/accounts/link/", {"email": "ada@example.org"})
    assert len(mail.outbox) == signin.LINKS_PER_HOUR


def test_confidential_form_from_link_needs_code(client, center):
    santos = User.objects.get(username="santos").person
    a = Assignment.objects.filter(
        person=santos, form_definition__confidentiality_class="mentoring", reporting_period=center
    ).first()
    url = signin.make_link(santos, santos.primary_email)
    client.post(url.replace("http://testserver", ""))
    r = client.get(f"/tasks/{a.pk}/")
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")
    r = client.get(r["Location"])
    assert "6-digit code" in r.content.decode()
    code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
    wrong = "000000" if code != "000000" else "111111"
    r = client.post("/accounts/code/", {"code": wrong, "next": f"/tasks/{a.pk}/"})
    assert "didn’t match" in r.content.decode()
    r = client.post("/accounts/code/", {"code": code, "next": f"/tasks/{a.pk}/"})
    assert r["Location"] == f"/tasks/{a.pk}/"
    assert client.get(f"/tasks/{a.pk}/").status_code == 200


def test_code_locks_after_five_wrong_tries(center):
    p = outside_person()
    signin.send_code(p)
    code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert not signin.check_code(p, wrong)
    assert not signin.check_code(p, code)


def test_password_sign_in_is_throttled(client, center):
    for _ in range(signin.FAILED_LOGIN_LIMIT):
        client.post("/accounts/login/", {"username": "okafor", "password": "wrong"})
    r = client.post("/accounts/login/", {"username": "okafor", "password": "Demo-Password-2026"})
    assert "too many sign-in attempts" in r.content.decode()
    assert "_auth_user_id" not in client.session


def test_period_open_and_reminder_emails(client, center):
    rows = emails.plan(center, "open")
    santos = next(r for r in rows if r["person"].last_name == "Santos")
    open_before = Assignment.objects.filter(
        person=santos["person"], reporting_period=center, status__in=["not_started", "in_progress"]
    ).count()
    assert santos["with_link"] and santos["forms"] and not santos["skip"]
    n, skipped = emails.send(center, "open")
    assert n == len([r for r in rows if not r["skip"]]) and n > 0
    msg = next(m for m in mail.outbox if m.to == [santos["email"]])
    assert center.name in msg.subject and link_from(msg) and santos["forms"][0] in msg.body
    # the personal link signs them in and lands on their tasks
    found = link_from(msg)
    r = client.post(found.group(1) + "?next=/tasks/")
    assert r["Location"] == "/tasks/"
    # a second "open" send skips everyone already e-mailed
    assert emails.send(center, "open")[0] == 0
    # the reminder lists only forms still to do (an exempted form drops off)
    a = Assignment.objects.filter(
        person=santos["person"], reporting_period=center, status__in=["not_started", "in_progress"]
    ).first()
    asg.exempt(None, a, "test")
    rem = next(r for r in emails.plan(center, "reminder") if r["person"] == santos["person"])
    assert len(rem["forms"]) == open_before - 1
    assert rem["skip"].startswith("Emailed")  # within 4 days of the "open" e-mail (MW 2026-10-28)
    PeriodEmail.objects.filter(period=center).update(sent_at=timezone.now() - timedelta(days=4))
    emails.send(center, "reminder")
    assert PeriodEmail.objects.filter(
        period=center, kind="reminder", person=santos["person"]
    ).exists()
    rem = next(r for r in emails.plan(center, "reminder") if r["person"] == santos["person"])
    assert rem["skip"].startswith("Emailed")


def test_emails_only_while_open(center):
    draft = ReportingPeriod.objects.filter(status="draft").first()
    with pytest.raises(emails.EmailError):
        emails.send(draft, "open")


def test_admin_email_page(client, center):
    client.force_login(User.objects.get(username="mwills"))
    html = client.get(f"/manage/periods/{center.pk}/emails/?kind=open").content.decode()
    assert "will get" in html and "Personal link" in html
    r = client.post(f"/manage/periods/{center.pk}/emails/send/", {"kind": "open"})
    assert r.status_code == 302 and len(mail.outbox) > 0


def test_turn_off_sign_in_ends_open_sessions(client, center):
    from django.test import Client

    okafor = User.objects.get(username="okafor")
    other = Client()
    other.force_login(okafor)
    assert other.get("/tasks/").status_code == 200
    client.force_login(User.objects.get(username="mwills"))
    client.post(f"/manage/people/{okafor.person.pk}/account/", {"enable": "0"})
    okafor.refresh_from_db()
    assert okafor.is_enabled is False
    r = other.get("/tasks/")
    assert r.status_code == 302 and "/accounts/login/" in r["Location"]
    # and no emailed link either, only a note that access is off
    client.post("/accounts/link/", {"email": okafor.person.primary_email})
    theirs = [m for m in mail.outbox if okafor.person.primary_email in m.to]
    assert theirs and not any(link_from(m) for m in theirs)
    assert "turned off" in theirs[-1].body
    client.post(f"/manage/people/{okafor.person.pk}/account/", {"enable": "1"})
    okafor.refresh_from_db()
    assert okafor.is_enabled is True


# ---------------------------------------------------------------- independent security review (2026-10-26)


def _link_session(client, person):
    url = signin.make_link(person, person.primary_email)
    client.post(url.replace("http://testserver", ""))


def _mentoring(person, period):
    return Assignment.objects.filter(
        person=person, form_definition__confidentiality_class="mentoring", reporting_period=period
    ).first()


def test_preview_and_opt_out_need_the_code_too(client, center):
    santos = User.objects.get(username="santos").person
    a = _mentoring(santos, center)
    _link_session(client, santos)
    r = client.get(f"/tasks/{a.pk}/preview/")
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")
    r = client.post(f"/tasks/{a.pk}/opt-out/", {})
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")


def _open_mentoring(person, period):
    """A confidential mentoring form this person can still change. The fictional seed fills in forms at random
    (a fixed seed, but its results shift whenever the number of forms changes), so set one up rather than hope
    one is still open: no answers yet, not started."""
    from apps.reporting.models import Response

    a = (
        Assignment.objects.filter(
            person=person,
            form_definition__confidentiality_class="mentoring",
            reporting_period=period,
        )
        .order_by("pk")
        .first()
    )
    Response.objects.filter(assignment=a).delete()
    Assignment.objects.filter(pk=a.pk).update(
        status="not_started", started_at=None, submitted_at=None
    )
    a.refresh_from_db()
    return a


def _enter_code(client, a):
    client.get(f"/accounts/code/?next=/tasks/{a.pk}/")
    code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
    client.post("/accounts/code/", {"code": code, "next": f"/tasks/{a.pk}/"})


def test_every_confidential_form_address_needs_the_code(client, center):
    """MW 2026-12-15: autosave, the Excel template and Edit again ran without the code check. Each address that
    reads or changes a confidential mentoring form asks for the code first, and changes nothing without it."""
    santos = User.objects.get(username="santos").person
    a = _open_mentoring(santos, center)
    done = (
        Assignment.objects.filter(
            person=santos,
            form_definition__confidentiality_class="mentoring",
            reporting_period=center,
        )
        .exclude(pk=a.pk)
        .first()
    )
    _link_session(client, santos)
    before = (a.responses.count(), a.status, a.updated_at)
    done_before = (done.responses.count(), done.status, done.updated_at)

    r = client.post(f"/tasks/{a.pk}/autosave/", {"q-item_01": "agree"})
    assert r.status_code == 403 and r.json() == {"ok": False, "reason": "code"}
    r = client.post(f"/tasks/{a.pk}/", {"action": "draft"})
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")
    r = client.post(f"/tasks/{a.pk}/", {"action": "submit"})
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")
    r = client.post(f"/tasks/{done.pk}/edit/", {})  # Edit again would reopen a submitted form
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")
    r = client.get(f"/tasks/{a.pk}/sheet/anything/")
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")
    r = client.get(f"/tasks/{a.pk}/print/")
    assert r.status_code == 302 and r["Location"].startswith("/accounts/code/")

    a.refresh_from_db()
    done.refresh_from_db()
    assert (a.responses.count(), a.status, a.updated_at) == before
    assert (done.responses.count(), done.status, done.updated_at) == done_before

    _enter_code(client, a)
    r = client.post(f"/tasks/{a.pk}/autosave/", {})
    assert r.status_code == 200 and r.json()["ok"] is True


def test_code_check_leaves_other_forms_and_password_sessions_alone(client, center):
    """The check is only for confidential mentoring forms opened from a link session."""
    from apps.reporting.models import Response

    santos = User.objects.get(username="santos")
    other = (
        Assignment.objects.filter(person=santos.person, reporting_period=center)
        .exclude(form_definition__confidentiality_class="mentoring")
        .order_by("pk")
        .first()
    )
    Response.objects.filter(assignment=other).delete()  # an open form, whatever the seed did
    Assignment.objects.filter(pk=other.pk).update(
        status="not_started", started_at=None, submitted_at=None
    )
    _link_session(client, santos.person)
    r = client.post(f"/tasks/{other.pk}/autosave/", {})
    assert r.status_code == 200 and r.json()["ok"] is True

    client.logout()
    client.force_login(santos)  # not a link session
    a = _open_mentoring(santos.person, center)
    r = client.post(f"/tasks/{a.pk}/autosave/", {})
    assert r.status_code == 200 and r.json()["ok"] is True


def test_admin_login_goes_through_the_throttled_page(client, center):
    r = client.get("/admin/login/?next=/admin/")
    assert r.status_code == 302 and r["Location"].startswith("/accounts/login/")
    r = client.post("/admin/login/", {"username": "mwills", "password": "x"})
    assert r.status_code == 302 and "_auth_user_id" not in client.session


def test_username_variants_share_one_failure_count(client, center):
    for _ in range(signin.FAILED_LOGIN_LIMIT):
        client.post("/accounts/login/", {"username": "okafor", "password": "wrong"})
    for variant in ("okafor ", " OKAFOR", "ｏｋａｆｏｒ"):
        r = client.post("/accounts/login/", {"username": variant, "password": "Demo-Password-2026"})
        assert "too many sign-in attempts" in r.content.decode(), variant
        assert "_auth_user_id" not in client.session


def test_forwarded_for_is_validated(client, center, settings):
    settings.TRUST_X_FORWARDED_FOR = True
    r = client.post(
        "/accounts/login/", {"username": "x", "password": "y"}, HTTP_X_FORWARDED_FOR="nope"
    )
    assert r.status_code == 200  # a bad header no longer breaks the page
    r = client.post("/accounts/link/", {"email": "a@b.org"}, HTTP_X_FORWARDED_FOR="nope")
    assert r.status_code == 200
    rf = __import__("django.test", fromlist=["RequestFactory"]).RequestFactory()
    req = rf.get("/", HTTP_X_FORWARDED_FOR="203.0.113.9", REMOTE_ADDR="127.0.0.1")
    assert signin.client_ip(req) == "203.0.113.9"
    req = rf.get("/", HTTP_X_FORWARDED_FOR="garbage", REMOTE_ADDR="127.0.0.1")
    assert signin.client_ip(req) == "127.0.0.1"


def test_link_requests_limited_per_address_of_origin(client, center):
    for i in range(signin.LINK_REQUESTS_PER_IP_HOUR + 2):
        client.post("/accounts/link/", {"email": f"nobody{i}@example.org"})
    outside_person()
    client.post("/accounts/link/", {"email": "ada@example.org"})
    assert len(mail.outbox) == 0  # this address of origin is over its hourly limit


def test_staff_never_get_links(center):
    p = outside_person()
    u = User.objects.create_user(username="staffer", email="ada@example.org", is_staff=True)
    assert u.person == p
    assert not signin.may_use_link(p)


def test_link_session_ends_when_made_administrator(client, center):
    from apps.accounts.models import ApplicationRole, UserRole

    santos = User.objects.get(username="santos")
    _link_session(client, santos.person)
    assert client.get("/tasks/").status_code == 200
    UserRole.objects.create(user=santos, role=ApplicationRole.objects.get(code="administrator"))
    r = client.get("/manage/")
    assert r.status_code == 302 and "/accounts/login/" in r["Location"]
    assert "_auth_user_id" not in client.session


def test_link_stops_working_when_its_address_is_removed(client, center):
    p = outside_person()
    url = signin.make_link(p, "ada@example.org")
    PersonEmail.objects.filter(person=p).update(email="ada-correct@example.org")
    r = client.post(url.replace("http://testserver", ""))
    assert "already been used or has expired" in r.content.decode()
    assert not User.objects.filter(person=p).exists()


def test_kstate_people_refused_links_when_sso_is_on(center, settings):
    p = Person.objects.create(
        first_name="K", last_name="Stater", institution="kansas state university"
    )
    PersonEmail.objects.create(person=p, email="k@ksu.edu", is_primary=True)
    settings.SIGNIN_LINKS_FOR_KSTATE = False
    assert not signin.may_use_link(p)
    p.institution = "Example University"
    p.save()
    assert signin.may_use_link(p)


def test_code_sends_limited(center):
    p = outside_person()
    assert all(signin.send_code(p) for _ in range(signin.CODES_PER_15_MIN))
    assert not signin.send_code(p)


def test_code_page_only_for_link_sessions(client, center):
    client.force_login(User.objects.get(username="santos"))
    r = client.get("/accounts/code/?next=/tasks/")
    assert r.status_code == 302 and r["Location"] == "/tasks/"
    assert len(mail.outbox) == 0


def test_code_goes_to_the_address_the_link_used(client, center):
    santos = User.objects.get(username="santos").person
    PersonEmail.objects.create(person=santos, email="santos-other@example.org", is_primary=False)
    url = signin.make_link(santos, "santos-other@example.org")
    client.post(url.replace("http://testserver", ""))
    a = _mentoring(santos, center)
    client.get(f"/accounts/code/?next=/tasks/{a.pk}/")
    assert mail.outbox[-1].to == ["santos-other@example.org"]


def test_turning_off_someone_without_an_account_explains_how(client, center):
    p = outside_person()
    client.force_login(User.objects.get(username="mwills"))
    r = client.post(f"/manage/people/{p.pk}/account/", {"enable": "0"}, follow=True)
    assert "untick “Active”" in r.content.decode()
    p.is_active = False
    p.save()
    assert not signin.may_use_link(p)


def test_link_opened_while_signed_in_is_never_blank(client, center):
    """MW 2026-12-01: opening a sign-in link while already signed in showed an empty page."""
    p = outside_person()
    url = signin.make_link(p, "ada@example.org")
    path = url.replace("http://testserver", "").split("?")[0]
    client.post(path)  # signs Ada in
    # her own second link: straight on, and the new link stays unused
    url2 = signin.make_link(p, "ada@example.org")
    path2 = url2.replace("http://testserver", "").split("?")[0]
    r = client.get(path2)
    assert r.status_code == 302
    assert SignInLink.objects.filter(person=p, used_at__isnull=True).exists()
    # someone else's link: the page shows, with its Sign in button
    other = Person.objects.create(first_name="Bo", last_name="Other", institution="Example U")
    PersonEmail.objects.create(person=other, email="bo@example.org", is_primary=True)
    path3 = signin.make_link(other, "bo@example.org").replace("http://testserver", "").split("?")[0]
    r = client.get(path3)
    assert "Signing in as" in r.content.decode()


# ---------------------------------------------------------------- an administrator sends a link (MW 2026-12-15)


def test_administrator_sends_a_sign_in_link_from_the_person_page(client, center):
    p = outside_person()
    client.login(username="mwills", password="Demo-Password-2026")
    page = client.get(f"/manage/people/{p.pk}/").content.decode()
    assert "Send a sign-in link" in page
    mail.outbox.clear()
    r = client.post(f"/manage/people/{p.pk}/send-link/")
    assert r.status_code == 302
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["ada@example.org"]
    m = link_from(mail.outbox[0])
    assert m and SignInLink.objects.get(person=p).purpose == "admin"
    from apps.audit.models import AuditLog

    assert AuditLog.objects.filter(
        entity_id=p.pk, new_value__signin_link_sent="by administrator"
    ).exists()
    # the link signs the person in, once
    other = type(client)()
    other.post(m.group(1))
    assert other.get("/tasks/").status_code == 200


def test_sending_links_keeps_the_same_limits(client, center):
    p = outside_person()
    client.login(username="mwills", password="Demo-Password-2026")
    mail.outbox.clear()
    for _ in range(3):
        client.post(f"/manage/people/{p.pk}/send-link/")
    r = client.post(f"/manage/people/{p.pk}/send-link/", follow=True)
    assert len(mail.outbox) == 3 and "in the last hour" in r.content.decode()


def test_no_link_for_administrators_or_people_without_email(client, center):
    client.login(username="mwills", password="Demo-Password-2026")
    admin = User.objects.get(username="mwills").person
    other_admin = (
        User.objects.filter(user_roles__role__code__in=["administrator", "center_leadership"])
        .exclude(username="mwills")
        .first()
    )
    target = other_admin.person if other_admin else admin
    page = client.get(f"/manage/people/{target.pk}/").content.decode()
    assert "Send a sign-in link" not in page
    mail.outbox.clear()
    r = client.post(f"/manage/people/{target.pk}/send-link/", follow=True)
    assert not mail.outbox and "never get sign-in links" in r.content.decode()

    nobody = Person.objects.create(first_name="No", last_name="Email")
    assert "Send a sign-in link" not in client.get(f"/manage/people/{nobody.pk}/").content.decode()
    r = client.post(f"/manage/people/{nobody.pk}/send-link/", follow=True)
    assert not mail.outbox and "no email on file" in r.content.decode()


def test_only_full_administrators_can_send_links(client, center):
    p = outside_person()
    viewer = User.objects.filter(user_roles__role__code="center_leadership").first()
    viewer.set_password("x-Password-2026!")
    viewer.save()
    client.login(username=viewer.username, password="x-Password-2026!")
    assert "Send a sign-in link" not in client.get(f"/manage/people/{p.pk}/").content.decode()
    mail.outbox.clear()
    assert client.post(f"/manage/people/{p.pk}/send-link/").status_code == 403
    assert not mail.outbox


# ---------------------------------------------------------------- set-password links for administrators (MW 2026-12-15)


def _set_password_url(msg):
    return re.search(r"http://testserver(/accounts/set-password/[^\s]+/)", msg.body).group(1)


def _other_admin():
    from apps.accounts.models import ApplicationRole, UserRole

    p = Person.objects.create(first_name="Heather", last_name="Director")
    PersonEmail.objects.create(person=p, email="hd@example.org", is_primary=True)
    u = User.objects.create_user("hdirector", "hd@example.org", None, person=p)
    u.set_unusable_password()
    u.save()
    UserRole.objects.create(user=u, role=ApplicationRole.objects.get(code="center_leadership"))
    return u


def test_administrator_chooses_own_password_from_an_emailed_link(client, center):
    heather = _other_admin()
    client.login(username="mwills", password="Demo-Password-2026")
    page = client.get(f"/manage/people/{heather.person.pk}/").content.decode()
    assert "Heather has no password yet." in page and "Send a set-password link" in page
    assert "Send a sign-in link" not in page
    mail.outbox.clear()
    client.post(f"/manage/people/{heather.person.pk}/send-set-password/")
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["hd@example.org"]
    assert "username, hdirector" in mail.outbox[0].body
    url = _set_password_url(mail.outbox[0])

    other = type(client)()
    r = other.get(url)  # Django moves the token into the session and redirects
    assert r.status_code == 302
    form_url = r["Location"]
    assert "Choose your password" in other.get(form_url).content.decode()
    r = other.post(form_url, {"new_password1": "short", "new_password2": "short"})
    assert "_auth_user_id" not in other.session and r.status_code == 200
    good = "Plasticity-Brain-2027!"
    r = other.post(form_url, {"new_password1": good, "new_password2": good})
    assert r.status_code == 302 and r["Location"] == "/accounts/login/"
    assert "_auth_user_id" not in other.session  # not signed in by the link
    heather.refresh_from_db()
    assert heather.check_password(good)
    assert other.login(username="hdirector", password=good)

    # the link works once
    third = type(client)()
    r = third.get(url, follow=True)
    assert "already been used or has expired" in r.content.decode()
    from apps.audit.models import AuditLog

    assert AuditLog.objects.filter(
        entity_id=heather.person.pk, new_value__set_password_link_sent="by administrator"
    ).exists()
    assert AuditLog.objects.filter(
        entity_id=heather.person.pk, new_value__password_set="from emailed link"
    ).exists()


def test_set_password_links_only_for_administrators(client, center):
    p = outside_person()
    client.login(username="mwills", password="Demo-Password-2026")
    mail.outbox.clear()
    r = client.post(f"/manage/people/{p.pk}/send-set-password/", follow=True)
    assert not mail.outbox and "only for administrators" in r.content.decode()
    me = User.objects.get(username="mwills").person
    r = client.post(f"/manage/people/{me.pk}/send-set-password/", follow=True)
    assert not mail.outbox and "Change password" in r.content.decode()


def test_set_password_link_expires(client, center, settings):
    heather = _other_admin()
    client.login(username="mwills", password="Demo-Password-2026")
    client.post(f"/manage/people/{heather.person.pk}/send-set-password/")
    url = _set_password_url(mail.outbox[-1])
    settings.PASSWORD_RESET_TIMEOUT = -1
    other = type(client)()
    assert "already been used or has expired" in other.get(url, follow=True).content.decode()


def test_view_only_administrators_cannot_send_set_password_links(client, center):
    heather = _other_admin()
    heather.set_password("x-Password-2026!")
    heather.save()
    client.login(username="hdirector", password="x-Password-2026!")
    me = User.objects.get(username="mwills").person
    mail.outbox.clear()
    assert client.post(f"/manage/people/{me.pk}/send-set-password/").status_code == 403
    assert not mail.outbox


# ---------------------------------------------------------------- administrator access (MW 2026-12-15)


def _level(person):
    from apps.accounts import admin_access

    person.refresh_from_db()
    return admin_access.level_of(getattr(person, "user", None))


def test_full_administrator_gives_view_only_access_to_someone_without_an_account(client, center):
    p = Person.objects.create(first_name="Heather", last_name="Director")
    PersonEmail.objects.create(person=p, email="hd@example.org", is_primary=True)
    client.login(username="mwills", password="Demo-Password-2026")
    page = client.get(f"/manage/people/{p.pk}/").content.decode()
    assert "Administrator access" in page and "Can look but can’t change" in page
    assert "Send a sign-in link" in page

    r = client.post(f"/manage/people/{p.pk}/admin-access/", {"level": "view"}, follow=True)
    assert "view-only administrator access" in r.content.decode()
    assert _level(p) == "view"
    u = User.objects.get(person=p)
    assert not u.has_usable_password()
    page = r.content.decode()
    assert "Send a set-password link" in page and "Send a sign-in link" not in page
    from apps.accounts import access

    assert access.can_view_admin(u) and not access.can_manage(u)
    assert not u.has_confidential_mentoring_access()  # the named grant is separate

    client.post(f"/manage/people/{p.pk}/admin-access/", {"level": "full"})
    u = User.objects.get(person=p)
    assert _level(p) == "full" and access.can_manage(u)
    client.post(f"/manage/people/{p.pk}/admin-access/", {"level": "none"})
    assert _level(p) == "none"
    from apps.audit.models import AuditLog

    assert list(
        AuditLog.objects.filter(entity_id=p.pk)
        .exclude(new_value__administrator_access=None)
        .order_by("pk")
        .values_list("new_value__administrator_access", flat=True)
    ) == ["view", "full", "none"]


def test_admin_access_ends_an_open_link_session(client, center):
    p = outside_person()
    other = type(client)()
    _link_session(other, p)
    assert other.get("/tasks/").status_code == 200
    client.login(username="mwills", password="Demo-Password-2026")
    client.post(f"/manage/people/{p.pk}/admin-access/", {"level": "view"})
    r = other.get("/tasks/")
    assert r.status_code == 302 and "/accounts/login/" in r["Location"]


def test_admin_access_guards(client, center):
    me = User.objects.get(username="mwills")
    client.login(username="mwills", password="Demo-Password-2026")
    r = client.post(f"/manage/people/{me.person.pk}/admin-access/", {"level": "none"}, follow=True)
    assert "can’t change your own" in r.content.decode()
    assert _level(me.person) == "full"
    nobody = Person.objects.create(first_name="No", last_name="Email")
    r = client.post(f"/manage/people/{nobody.pk}/admin-access/", {"level": "view"}, follow=True)
    assert "no email on file" in r.content.decode() and _level(nobody) == "none"
    r = client.post(f"/manage/people/{nobody.pk}/admin-access/", {"level": "owner"}, follow=True)
    assert "Choose None, View only, or Full" in r.content.decode()


def test_the_last_full_administrator_stays(center):
    from apps.accounts import admin_access
    from apps.accounts.models import UserRole

    full = list(admin_access._full_admins())
    keep, by = full[0], None
    for u in full[1:]:
        UserRole.objects.filter(user=u, role__code="administrator").delete()
    other_full = outside_person()
    by = User.objects.create_user("by", "by@example.org", None, person=other_full)
    changed, text = admin_access.set_level(keep.person, "none", by)
    assert not changed and "at least one full Administrator" in text


def test_view_only_administrators_cannot_change_access(client, center):
    p = outside_person()
    viewer = User.objects.filter(user_roles__role__code="center_leadership").first()
    viewer.set_password("x-Password-2026!")
    viewer.save()
    client.login(username=viewer.username, password="x-Password-2026!")
    page = client.get(f"/manage/people/{p.pk}/").content.decode()
    assert 'name="level"' not in page
    assert client.post(f"/manage/people/{p.pk}/admin-access/", {"level": "full"}).status_code == 403
    assert _level(p) == "none"
