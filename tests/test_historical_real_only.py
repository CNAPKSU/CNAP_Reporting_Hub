"""Only CNAP's own prior-year numbers go on the site (MW 2026-12-01).

Made-up sample values for the Team Synergy, Administrative Core, and Grant Writing Program surveys had been
loaded as Years 6 to 9 history. They are replaced by the real Team Science site-visit numbers, and the import
now refuses any row marked fictional or sample."""

import csv
from pathlib import Path

import pytest
from django.conf import settings

from apps.analytics.historical import import_file

HIST = Path(settings.BASE_DIR) / "fixtures" / "historical"


def test_shipped_history_has_no_made_up_rows():
    for name in ("aggregates_y6_y9.csv", "overall_y6_y9.csv"):
        for r in csv.DictReader((HIST / name).open()):
            src = r["source"].lower()
            assert "fictional" not in src and "sample" not in src, (name, r["form_code"])


def test_team_science_history_comes_from_the_site_visit_file():
    """Spot checks against Team Science Survey Data - Year 9 Site Visit.docx (Table 2)."""
    rows = {
        (r["measure_code"], r["period"]): r
        for r in csv.DictReader((HIST / "aggregates_y6_y9.csv").open())
        if r["form_code"].startswith("ts_")
    }
    assert len(rows) == 168
    assert rows[("ts_synergy_05", "Y6 Fall")]["mean"] == "3.6"
    assert rows[("ts_synergy_05", "Y9 Spring")]["sd"] == "1.1"
    assert rows[("ts_admin_05", "Y7 Spring")]["mean"] == "3.8"
    assert rows[("ts_grant_writing_02", "Y9 Fall")]["mean"] == "4.8"
    assert all(r["source"].startswith("Team Science Survey Data") for r in rows.values())
    overall = {
        (r["form_code"], r["period"]): r["mean"]
        for r in csv.DictReader((HIST / "overall_y6_y9.csv").open())
    }
    assert overall[("ts_synergy", "Y8 Fall")] == "3.9"
    assert overall[("ts_grant_writing", "Y9 Fall")] == "4.7"


@pytest.mark.django_db
def test_import_refuses_rows_marked_fictional(tmp_path):
    src = HIST / "aggregates_y6_y9.csv"
    rows = list(csv.DictReader(src.open()))
    bad = dict(rows[0], form_code="ts_synergy", source="Fictional sample center")
    path = tmp_path / "with_sample.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows([rows[0], bad])
    with pytest.raises(ValueError, match="fictional or sample"):
        import_file(path)
