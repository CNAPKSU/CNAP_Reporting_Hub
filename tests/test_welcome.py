"""Home's one-time welcome for new people, and the NIH ID card (MW 2026-12-16)."""

from django.test import override_settings
from django.urls import reverse

from apps.people.models import Person

from .conftest import make_person, make_user, relate

ON = {"UI_PROTOTYPE": True, "UI_PROTOTYPE_ONLY": True}


def _member(reference, code="cnap_member", username="newbie", project=None):
    p = make_person("Nia", "Newcomer")
    relate(p, reference["types"][code], project=project)
    return make_user(p, username=username)


@override_settings(**ON)
def test_new_person_sees_welcome_until_they_answer(client, reference):
    u = _member(reference)
    client.force_login(u)
    assert "Welcome to the CNAP Member Hub." in client.get("/").content.decode()
    r = client.post(reverse("portal:welcome_done"), {"go": "later"})
    assert r.status_code == 302 and r.url == reverse("home")
    assert Person.objects.get(pk=u.person_id).welcomed_at is not None
    assert "Welcome to the CNAP Member Hub." not in client.get("/").content.decode()


@override_settings(**ON)
def test_check_my_details_opens_profile(client, reference):
    u = _member(reference)
    client.force_login(u)
    r = client.post(reverse("portal:welcome_done"), {"go": "profile"})
    assert r.url == reverse("portal:profile") + "#details"
    assert 'id="details"' in client.get(reverse("portal:profile")).content.decode()


@override_settings(**ON)
def test_missing_nih_ids_get_a_card(client, reference, projects):
    proj = projects["A"]
    u = _member(reference, code="project_leader", username="pl", project=proj)
    client.force_login(u)
    html = client.get("/").content.decode()
    assert "For NIH reporting" in html and "eRA Commons ID" in html
    p = Person.objects.get(pk=u.person_id)
    p.era_commons_id, p.orcid = "NNEWCOMER", "0000-0002-1825-0097"
    p.save()
    assert "For NIH reporting" not in client.get("/").content.decode()
