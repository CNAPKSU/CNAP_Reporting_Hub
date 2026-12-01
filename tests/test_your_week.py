"""Home's "Your week": most urgent first, and sparse weeks filled in (MW 2026-12-01)."""

from datetime import date, timedelta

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
