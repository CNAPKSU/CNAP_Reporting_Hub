"""MW 2026-11-29: every NeuroSync "Sign up" opens the Spring 2027 sign-up sheet."""

import pytest
from django.conf import settings
from django.test import override_settings

from apps.accounts import access
from apps.accounts.models import User
from tests.test_nih_documents import center  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_sign_up_links_open_the_sheet(client, center):
    client.force_login(next(u for u in User.objects.all() if access.can_manage(u)))
    url = settings.NEUROSYNC_SIGNUP_URL.replace("&", "&amp;")
    ns = client.get("/neurosync/").content.decode()
    assert (
        ns.count(url) >= 14
        and "mailto:cnap@ksu.edu?subject=Presenting%20at%20NeuroSync%20on" not in ns
    )
    assert url in client.get("/events/").content.decode()
