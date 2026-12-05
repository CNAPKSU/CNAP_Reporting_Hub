"""Every funding opportunity links to its announcement, or to a page about the program when there is no
announcement, such as IDeA co-funding (MW 2026-12-05)."""

import importlib
import json
from html import unescape
from pathlib import Path

import pytest
from django.apps import apps as django_apps
from django.core.management import call_command
from django.test import override_settings

from apps.outcomes.models import FundingOpportunity

PW = "Demo-Password-2026"
FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "funding" / "opportunities.json"
migration = importlib.import_module("apps.outcomes.migrations.0021_funding_links")


@pytest.fixture
def center(db):
    call_command("seed", "--fictional", verbosity=0)


def test_every_opportunity_in_the_starting_list_has_a_link():
    rows = json.loads(FIXTURE.read_text())["opportunities"]
    missing = [r["name"] for r in rows if not r.get("url")]
    assert not missing, missing


# The Member Hub design, where the cards have buttons; tests default to the older list.
@override_settings(UI_PROTOTYPE=True, UI_PROTOTYPE_ONLY=True)
def test_cofunding_links_the_program_page_and_others_the_announcement(client, center):
    assert client.login(username="okafor", password=PW)
    html = unescape(client.get("/funding/").content.decode())
    assert 'class="fp-ops"' in html  # the Member Hub cards, not the older list
    cofund = FundingOpportunity.objects.get(tracker_id="cofund")
    assert cofund.url_is_program_page
    assert f'href="{cofund.url}"' in html
    assert "Read about the program" in html
    assert "Read the announcement" in html


def test_the_migration_adds_links_and_keeps_edits_made_on_the_site(center):
    sure = FundingOpportunity.objects.get(tracker_id="sure")
    sure.url = ""
    sure.name = "SuRE, as MW renamed it"
    sure.deadline_text = "Check the NIH Guide"
    sure.save()
    brespad = FundingOpportunity.objects.get(tracker_id="brespad")
    brespad.url = "https://example.org/kept"
    brespad.save()

    migration.forwards(django_apps, None)

    sure.refresh_from_db()
    assert sure.url.endswith("PAR-25-414.html")
    assert sure.name == "SuRE, as MW renamed it"
    assert sure.deadline_text == "May 28, 2027"
    brespad.refresh_from_db()
    assert brespad.url == "https://example.org/kept"


def test_admins_can_mark_a_link_as_a_program_page(client, center):
    assert client.login(username="mwills", password=PW)
    o = FundingOpportunity.objects.get(tracker_id="brespad")
    html = client.get(f"/manage/funding/opportunities/{o.pk}/").content.decode()
    assert 'name="url_is_program_page"' in html
