"""Home's "Your week": most urgent first, and sparse weeks filled in (MW 2026-12-01)."""

from datetime import date, timedelta

import pytest

from apps.portal.hub import your_week

TODAY = date(2026, 12, 1)


def _ns(days):
    return {"next": {"day": TODAY + timedelta(days=days), "weekday": "Wednesday"}}


def _cal(*rows):
    return {"data": {"events": list(rows)}}


def test_cards_run_soonest_first():
    rep = {"todo": 3, "days": 9}
    center = {"days": 2}
    picked = [{"days": 30}]
    wk = your_week(TODAY, rep, center, picked, _ns(5), _cal())
    assert wk["wk"] == ["center", "ns", "rep", "match"]


def test_finished_reporting_goes_last():
    wk = your_week(TODAY, {"todo": 0, "days": 1}, {"days": 2}, [{"days": 40}], _ns(30), _cal())
    assert wk["wk"][0] == "center" and wk["wk"][-1] == "rep"


def test_sparse_week_is_filled_with_the_next_talk_and_event():
    ev = [
        "2026-12-09",
        "3:30 p.m.",
        "ctr",
        "Research Roundup",
        None,
        "/events/",
        "3:30 to 4:30 p.m.",
        "",
        "",
    ]
    wk = your_week(TODAY, None, {"days": 2}, [], _ns(14), _cal(ev))
    assert wk["wk"] == ["center", "ev", "ns"]
    # a talk two weeks out fills the card but is not "this week"
    assert wk["ns_soon"] is None and wk["ns_card"]["day"] == TODAY + timedelta(days=14)
    assert wk["ev_next"]["title"] == "Research Roundup"


def test_no_fillers_when_three_cards_apply():
    wk = your_week(TODAY, {"todo": 1, "days": 5}, {"days": 2}, [{"days": 20}], _ns(14), _cal())
    assert wk["wk"] == ["center", "rep", "match"] and wk["ev_next"] is None


@pytest.mark.django_db
def test_guide_year_follows_the_date():
    from apps.portal.hub import guide_year

    g = guide_year(date(2026, 12, 1))
    assert g["start"] == date(2026, 6, 1) and g["end"] == date(2027, 5, 31)
    assert g["week"] == 27
    assert 50 < g["today_pct"] < 51
    # with no sessions set up, the usual November and April-May weeks are shaded
    assert [round(s["left"]) for s in g["spans"]] == [44, 87]
    # before June 1 it is still the previous grant year
    assert guide_year(date(2027, 5, 20))["start"] == date(2026, 6, 1)
    assert guide_year(date(2027, 6, 1))["week"] == 1


def test_third_card_when_no_talk_is_scheduled():
    """MW 2026-12-01: with no NeuroSync talk ahead, the next deadline, then the interests card, fill the strip."""
    ev = ["2026-12-02", "4 p.m.", "ctr", "Seminar", None, "/events/", "4 p.m.", "", ""]
    due = [
        "2026-12-15",
        "All day",
        "due",
        "Deadline: Higuchi awards",
        None,
        "/funding/",
        "",
        "",
        "",
    ]
    wk = your_week(TODAY, None, {"days": 2}, [], {"next": None}, _cal(ev, due))
    assert wk["wk"] == ["ev", "center", "due"]
    assert wk["due_next"]["title"] == "Higuchi awards"
    wk = your_week(TODAY, None, {"days": 2}, [], {"next": None}, _cal(ev))
    assert wk["wk"] == ["ev", "center", "interests"]


def test_new_project_leader_sees_first_month():
    """MW 2026-12-01: Your first month moved to the guide; a new project leader gets a card for it."""
    wk = your_week(TODAY, None, None, [], {"next": None}, _cal(), first_month=5)
    assert wk["wk"][0] == "first"
    wk = your_week(TODAY, None, None, [], {"next": None}, _cal())
    assert "first" not in wk["wk"]
