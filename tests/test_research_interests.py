"""Research interests on Profile (MW 2026-12-16). Members write a sentence or two and tick topics; the CNAP team sees
them on the People page and beside each name when adding a funding match. Home's card opens the section."""

from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.outcomes.models import FundingOpportunity
from apps.people.models import RESEARCH_TOPICS, Person

from .conftest import make_person, make_user, relate


@pytest.fixture
def member(reference):
    p = make_person("Avery", "Sample")
    relate(p, reference["types"]["cnap_member"])
    return make_user(p, username="avery")


@pytest.fixture
def evaluator(reference):
    u = make_user(
        make_person("Morgan", "Wills"), username="mw", role=reference["roles"]["administrator"]
    )
    u.user_permissions.add(Permission.objects.get(codename="view_identified_survey_responses"))
    return u


def test_profile_offers_the_section_with_every_topic(client, member):
    client.force_login(member)
    html = client.get(reverse("portal:profile")).content.decode()
    assert 'id="interests"' in html and "Your research interests" in html
    assert 'name="research_interests"' in html
    for code, label in RESEARCH_TOPICS:
        assert f'value="{code}"' in html and label in html


def test_saving_keeps_words_and_known_topics_only(client, member):
    client.force_login(member)
    r = client.post(
        reverse("portal:profile"),
        {
            "action": "interests",
            "research_interests": "  Sleep and memory in older adults.  ",
            "research_topics": ["sleep", "made_up", "learning_memory"],
        },
    )
    assert r.status_code == 302 and r.url.endswith("#interests")
    p = Person.objects.get(pk=member.person.pk)
    assert p.research_interests == "Sleep and memory in older adults."
    assert p.research_topics == ["learning_memory", "sleep"]
    assert p.research_summary == "Learning and memory, Sleep. Sleep and memory in older adults."
    # the other profile fields are untouched by this form
    assert p.department == member.person.department


def test_other_topic_needs_its_own_words(client, member):
    client.force_login(member)
    url = reverse("portal:profile")
    client.post(url, {"action": "interests", "research_topics": ["other"]})
    assert Person.objects.get(pk=member.person.pk).research_topics == []
    client.post(
        url,
        {"action": "interests", "research_topics": ["other"], "research_topic_other": "Pain"},
    )
    p = Person.objects.get(pk=member.person.pk)
    assert p.research_topics == ["other"] and p.research_topic_labels == ["Pain"]
    # unticking Other clears the words
    client.post(
        url, {"action": "interests", "research_topics": ["sleep"], "research_topic_other": "Pain"}
    )
    p = Person.objects.get(pk=member.person.pk)
    assert p.research_topic_other == "" and p.research_topic_labels == ["Sleep"]


def test_profile_says_how_interests_are_used(client, member):
    client.force_login(member)
    html = client.get(reverse("portal:profile")).content.decode()
    assert "How the CNAP team uses this" in html
    assert "Only the CNAP team sees what you write here" in html


def test_admin_sees_interests_on_people_page_and_match_picker(client, member, evaluator):
    p = member.person
    p.research_interests = "EEG during sleep."
    p.research_topics = ["imaging_eeg"]
    p.save()
    client.force_login(evaluator)
    page = client.get(reverse("manage:person", args=[p.pk])).content.decode()
    assert "EEG during sleep." in page and "Imaging and EEG" in page
    o = FundingOpportunity.objects.create(name="Fictional award", source_kind="foundation")
    page = client.get(reverse("manage:funding_opportunity", args=[o.pk])).content.decode()
    assert 'data-interests="Imaging and EEG. EEG during sleep."' in page
    assert 'id="fo-int"' in page


def test_home_card_opens_the_section():
    home = (Path(settings.BASE_DIR) / "templates/hub/home.html").read_text()
    assert "{% url 'portal:profile' %}#interests" in home
    js = (Path(settings.BASE_DIR) / "static/js/foldall.js").read_text()
    assert "location.hash" in js and "set(owner, true)" in js
