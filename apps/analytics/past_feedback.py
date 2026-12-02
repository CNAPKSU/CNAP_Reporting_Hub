"""Earlier feedback: what members wrote in past sessions, before the Hub (MW 2026-12-01).

The data lives in fixtures/historical/feedback_<group>.json, one file per survey group. Each deploy loads it again.
Themes and comments are replaced from the file. An admin's approval of drafted themes is kept as long as the
session's themes are unchanged; if the file changes a drafted session's themes, the session needs checking again.
"""

import json
from pathlib import Path

from django.conf import settings
from django.db import transaction

from .models import PastFeedbackComment, PastFeedbackSession, PastFeedbackTheme

GROUPS = {
    "team_science": {
        "name": "Team Science",
        "forms": ("ts_synergy", "ts_admin_core", "ts_grant_writing", "ts_reporting_hub"),
    },
}
MONTHS = {1: "January", 6: "June"}


def group_for_form(code):
    return next((g for g, v in GROUPS.items() if code in v["forms"]), None)


def _real(path, data):
    """Only real past feedback: refuse a file whose sources or notes say it is sample or fictional."""
    for s in data["sessions"]:
        text = f"{s.get('source_file', '')} {s.get('note', '')}".lower()
        if "fictional" in text or "sample" in text:
            raise ValueError(f"{path} looks like sample data; refusing to load it.")


@transaction.atomic
def import_feedback(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    _real(path, data)
    group = data["group"]
    keep = []
    for s in data["sessions"]:
        sess, _ = PastFeedbackSession.objects.get_or_create(
            group=group,
            year=s["year"],
            month=s["month"],
            defaults={"grant_year": s["grant_year"], "source": s["source"]},
        )
        new_themes = [(t["kind"], t["topic"], t["text"]) for t in s["themes"]]
        old_themes = list(sess.themes.values_list("kind", "topic", "text"))
        if old_themes != new_themes:
            sess.approved_at = None
            sess.approved_by = None
        sess.grant_year = s["grant_year"]
        sess.respondents = s.get("respondents")
        sess.source = s["source"]
        sess.source_file = s.get("source_file", "")
        sess.note = s.get("note", "")
        sess.save()
        sess.themes.all().delete()
        PastFeedbackTheme.objects.bulk_create(
            PastFeedbackTheme(session=sess, kind=k, topic=tp, text=tx, sort=i)
            for i, (k, tp, tx) in enumerate(new_themes)
        )
        sess.comments.all().delete()
        PastFeedbackComment.objects.bulk_create(
            PastFeedbackComment(session=sess, prompt=c["prompt"], text=c["text"], sort=i)
            for i, c in enumerate(s["comments"])
        )
        keep.append(sess.pk)
    PastFeedbackSession.objects.filter(group=group).exclude(pk__in=keep).delete()
    return len(keep)


def import_all():
    folder = Path(settings.BASE_DIR) / "fixtures" / "historical"
    return sum(import_feedback(p) for p in sorted(folder.glob("feedback_*.json")))


def view_model(group, *, admin, year=None, topic=None, show=None, order="new", check=False):
    """Sessions grouped by grant year, filtered. Members never see drafted themes that are not approved."""
    qs = PastFeedbackSession.objects.filter(group=group).prefetch_related("themes", "comments")
    sessions = list(qs)
    if not admin:
        sessions = [s for s in sessions if not s.needs_check]
    if check and admin:
        sessions = [s for s in sessions if s.needs_check]
    if year:
        sessions = [s for s in sessions if str(s.grant_year) == str(year)]
    sessions.sort(key=lambda s: (s.year, s.month), reverse=(order != "old"))
    years, out = [], {}
    for s in sessions:
        themes = list(s.themes.all())
        if topic:
            themes = [t for t in themes if t.topic == topic]
        well = [t for t in themes if t.kind == "well"] if show != "suggestion" else []
        sugg = [t for t in themes if t.kind == "suggestion"] if show != "well" else []
        if (topic or show) and not (well or sugg):
            continue
        row = {
            "s": s,
            "label": f"{MONTHS.get(s.month, s.month)} {s.year}",
            "well": well,
            "sugg": sugg,
            "comments": list(s.comments.all()) if admin else [],
        }
        if s.grant_year not in out:
            out[s.grant_year] = []
            years.append(s.grant_year)
        out[s.grant_year].append(row)
    all_years = sorted({s.grant_year for s in qs}, reverse=True)
    return {
        "years": [
            {"n": y, "span": f"{2016 + y}–{str(2017 + y)[2:]}", "rows": out[y]} for y in years
        ],
        "all_years": all_years,
        "topics": PastFeedbackTheme.Topic.choices,
        "to_check": sum(1 for s in qs if s.needs_check),
    }
