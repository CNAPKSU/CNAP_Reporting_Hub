"""The sidebar folds behind a Menu button on narrow screens on every page (MW 2026-12-16), including
pages not yet in the new design, such as Profile."""

from pathlib import Path

from django.conf import settings
from django.urls import reverse

from .conftest import make_person, make_user, relate


def test_profile_has_menu_button_that_controls_the_sidebar(client, reference):
    person = make_person("Ada", "Narrow")
    relate(person, reference["types"]["cnap_member"])
    client.force_login(make_user(person))
    page = client.get(reverse("portal:profile")).content.decode()
    assert 'class="px-menu"' in page
    assert 'aria-controls="px-sidenav"' in page
    assert 'id="px-sidenav"' in page


def test_plain_pages_fold_the_sidebar_below_860px():
    css = (Path(settings.BASE_DIR) / "static/css/app.css").read_text()
    assert "body:not(.proto) .px-menu { display: none; }" in css
    assert (
        "body:not(.proto) .side .who, body:not(.proto) .side nav, body:not(.proto) .side .foot { display: none;"
        in css
    )
