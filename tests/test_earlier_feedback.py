"""Earlier feedback: past themes by session, approved before members see drafted ones (MW 2026-12-01)."""

import json

import pytest
from django.conf import settings
from django.test import override_settings

from apps.accounts import access
from apps.accounts.models import User
from apps.analytics.models import PastFeedbackSession
from apps.analytics.past_feedback import group_for_form, import_all, import_feedback
from tests.test_nih_documents import center  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
FILE = settings.BASE_DIR / "fixtures" / "historical" / "feedback_team_science.json"
URL = "/results/earlier/team_science/"


def _admin():
    return next(u for u in User.objects.all() if access.can_manage(u))


def _member():
    return next(
        u
        for u in User.objects.order_by("pk")
        if u.is_enabled and not u.is_staff and not u.is_superuser and not access.can_view_admin(u)
    )


def test_all_eight_team_science_sessions_load():
    assert import_all() == 8
    s = PastFeedbackSession.objects.filter(group="team_science")
    assert s.count() == 8
    assert {x.grant_year for x in s} == {6, 7, 8, 9}
    assert sum(1 for x in s if x.needs_check) == 4  # drafted from comments
    assert all(x.comments.exists() for x in s)
    assert (
        group_for_form("ts_synergy") == "team_science" and group_for_form("mentee_survey") is None
    )
    # loading again changes nothing
    assert import_all() == 8 and PastFeedbackSession.objects.count() == 8


def test_sample_files_are_refused(tmp_path):
    data = json.loads(FILE.read_text())
    data["sessions"][0]["source_file"] = "Fictional sample center.xlsx"
    p = tmp_path / "feedback_x.json"
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        import_feedback(p)


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_members_see_approved_themes_only_and_no_comments(client, center):
    import_all()
    jan26 = PastFeedbackSession.objects.get(group="team_science", year=2026, month=1)
    jun26 = PastFeedbackSession.objects.get(group="team_science", year=2026, month=6)
    comment = jun26.comments.first().text
    client.force_login(_member())
    page = client.get(URL).content.decode()
    assert jun26.themes.first().text.replace("'", "&#x27;") in page
    assert jan26.themes.first().text not in page  # drafted, not yet approved
    assert comment[:40] not in page
    assert client.post(URL, {"session": jan26.pk}).status_code == 403


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_admin_sees_comments_and_approves_drafted_themes(client, center):
    import_all()
    jan26 = PastFeedbackSession.objects.get(group="team_science", year=2026, month=1)
    client.force_login(_admin())
    page = client.get(URL).content.decode()
    assert "Drafted from comments" in page and "Comments (" in page
    assert "4 sessions have themes Claude drafted" in page
    client.post(URL, {"session": jan26.pk})
    jan26.refresh_from_db()
    assert jan26.approved_at and not jan26.needs_check
    # a reload keeps the approval while the themes are unchanged
    import_all()
    jan26.refresh_from_db()
    assert jan26.approved_at
    # filters
    page = client.get(URL + "?topic=reporting&show=suggestion").content.decode()
    assert "Piestar" in page and "<h3>Working well</h3>" not in page
