"""The CNAP Member Hub homepage (MW 2026-11-13), built from the approved homepage prototype
(design/prototypes/member-hub/).

Presentation only. Every number, name, and date that describes the person or the Center comes from
records the app already keeps: the person's relationships, the open reporting session and their
assignments, funding matches and news, funding events and deadlines, NeuroSync talks, and the cores.
Nothing here writes to the database, and nothing changes who may see what: the person sees their own
tasks and matches, and the same Center-wide funding news, events, and talks the rest of the app shows
every member.

Sections the app has no records for yet (research stories, community profiles and threads, the
listserv, site-visit photos) render the prototype's sample content under a visible "Sample content"
note. docs/member-hub-homepage.md lists each one and the backend it needs.
"""

import re
from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone

from apps.accounts import access
from apps.common.templatetags.cnap import duration
from apps.outcomes import funding, rppr
from apps.people.models import Core, PersonRelationship
from apps.reporting.models import Assignment, ReportingPeriod, SpeakerTalk

from . import presenters

MENTOR_CODES = ("primary_mentor", "pilot_mentor")
LED_CODES = ("project_leader", "pilot_awardee")
CORE_ROLE_WORDS = {"core_user": "user", "core_director": "director", "core_staff": "staff"}
# MW 2026-11-13: "talks are on Wednesday at 2:30 to 3:30. Refreshments provided. In Leadership Room 127."
NEUROSYNC_WHERE = "Leadership Room 127"


def _strip_abbrev(name):
    """'Pilot Project Leader (PPL)' -> 'Pilot Project Leader'."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", name)


def _md(d):
    return f"{d:%B} {d.day}"


def _wmd(d):
    return f"{d:%A}, {d:%B} {d.day}"


def _first_sentence(text):
    text = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return text


def role_lines(person, rels):
    """The person's current roles in plain words, then who mentors them."""
    lines = []
    for r in rels:
        code = r.relationship_type.code
        if r.core_id and code in CORE_ROLE_WORDS:
            words = f"{r.core.name} {CORE_ROLE_WORDS[code]}"
        else:
            words = _strip_abbrev(r.relationship_type.name)
        if words not in lines:
            lines.append(words)
    projects = [
        r.project_id for r in rels if r.project_id and r.relationship_type.code in LED_CODES
    ]
    if projects:
        today = timezone.localdate()
        mentors = (
            PersonRelationship.objects.filter(
                project_id__in=projects,
                relationship_type__code__in=MENTOR_CODES,
                effective_from__lte=today,
            )
            .exclude(effective_to__lt=today)
            .exclude(person=person)
            .select_related("person")
        )
        for m in mentors:
            words = f"Mentored by {m.person.full_name}"
            if words not in lines:
                lines.append(words)
    return lines


def _period_for(person):
    return (
        ReportingPeriod.objects.filter(status="open", assignments__person=person)
        .distinct()
        .order_by("-display_order")
        .first()
    )


def reporting(person):
    """The person's open reporting session, in the words the homepage uses, or None."""
    period = _period_for(person)
    if not period:
        return None
    mine = list(
        Assignment.objects.filter(person=person, reporting_period=period).select_related(
            "form_definition", "form_version", "project", "core", "completion_pathway"
        )
    )
    if not mine:
        return None
    t = presenters.task_list(person, period, mine)
    today = timezone.localdate()
    due = timezone.localtime(period.due_at).date()
    days = (due - today).days
    left = presenters.todo_summary(t["todo_surveys"], t["todo_reports"])
    left_words = presenters.todo_summary(t["todo_surveys"], t["todo_reports"], words=True)
    left_n = (t["todo_surveys"] or 0) + (t["todo_reports"] or 0)
    return {
        "period": period,
        "name": f"{period.name} reporting",
        "total": t["total"],
        "todo": t["todo"],
        "done_n": t["done_n"],
        "left": left,
        "left_sentence": f"{left_words[:1].upper()}{left_words[1:]} {'remains' if left_n == 1 else 'remain'}",
        "time": duration(t["minutes_left"]) if t["minutes_left"] else "",
        "due": due,
        "due_words": _wmd(due),
        "days": days,
        "kind": "red" if days <= 3 else "amber",
        "when": (
            f"Due in {days} days"
            if days > 1
            else "Due tomorrow"
            if days == 1
            else "Due today"
            if days == 0
            else "Past due"
        ),
        "closes": (
            f"closes in {days} days"
            if days > 1
            else "closes tomorrow"
            if days == 1
            else "closes today"
            if days == 0
            else f"was due {_md(due)}"
        ),
        "pct_dash": round(6 * t["done_n"] / t["total"], 2) if t["total"] else 0,
    }


def center_reporting():
    """For administrators: where the open reporting session stands, as on their dashboard."""
    from apps.common.enums import COMPLETE_STATUSES, AssignmentStatus

    period = ReportingPeriod.objects.filter(status="open").order_by("-display_order").first()
    if not period:
        return None
    # Counted the way the administrator home counts them: exempt assignments are left out.
    rows = list(
        Assignment.objects.filter(reporting_period=period)
        .exclude(status=AssignmentStatus.EXEMPT)
        .values_list("person_id", "status")
    )
    if not rows:
        return None
    people, open_people = set(), set()
    for pid, st in rows:
        people.add(pid)
        if st not in COMPLETE_STATUSES:
            open_people.add(pid)
    due = timezone.localtime(period.due_at).date()
    return {
        "period": period,
        "people": len(people),
        "finished": len(people) - len(open_people),
        "forms": len(rows),
        "forms_done": sum(1 for _, st in rows if st in COMPLETE_STATUSES),
        "due_words": _wmd(due),
        "days": (due - timezone.localdate()).days,
    }


def _talk_row(t):
    end = timezone.localtime(t.ends_at)
    day = end.date()
    # The series runs 2:30 to 3:30 (MW 2026-11-13). A talk that ends at 3:30 shows the series time;
    # any other talk shows only when it ends, because the app records the end, not the start.
    standard = (end.hour, end.minute) == (15, 30)
    return {
        "t": t,
        "day": day,
        "weekday": f"{day:%A}",
        "date_words": _wmd(day),
        "time": "2:30 to 3:30 p.m."
        if standard
        else f"Ends {end:%-I:%M %p}".replace("AM", "a.m.").replace("PM", "p.m."),
        "chip_time": "2:30 p.m." if standard else f"to {end:%-I:%M}",
        "speaker": t.speaker,
        "initials": (t.speaker.first_name[:1] + t.speaker.last_name[:1]).upper(),
        "dept": t.speaker.department or t.speaker.institution,
    }


def neurosync(now=None):
    now = now or timezone.now()
    upcoming = list(
        SpeakerTalk.objects.filter(ends_at__gte=now)
        .select_related("speaker")
        .order_by("ends_at")[:6]
    )
    rows = [_talk_row(t) for t in upcoming]
    return {"next": rows[0] if rows else None, "later": rows[1:]}


def _funding_rows(person, today):
    rows = funding.picked_for(person, today)
    out = []
    week_ago = timezone.now() - timedelta(days=7)
    added = {
        m.opportunity_id: m.added_at for m in person.funding_matches.filter(ended_at__isnull=True)
    }
    for r in rows:
        o = r["o"]
        n = funding.days_left(o, today)
        if n is not None and n < 0:
            continue
        out.append(
            {
                **r,
                "days": n,
                "soon": n is not None and n <= 14,
                "is_new": bool(added.get(o.pk) and added[o.pk] >= week_ago),
                "why_line": _first_sentence(r["why"]),
                "eyebrow": " · ".join(x for x in (o.sponsor, o.mechanism) if x),
            }
        )
    return out


def _clock(t):
    """2:30 p.m., 9 a.m."""
    h = t.hour % 12 or 12
    m = f":{t.minute:02d}" if t.minute else ""
    return f"{h}{m} {'a.m.' if t.hour < 12 else 'p.m.'}"


def calendar(person, today, picked):
    """The calendar's items for the academic year around today, from records the app keeps."""
    start = date(today.year if today.month >= 8 else today.year - 1, 8, 1)
    end = date(start.year + 1, 7, 31)
    ev = []
    ns_url = reverse("portal:hub_neurosync")
    talks = SpeakerTalk.objects.filter(
        ends_at__date__gte=start, ends_at__date__lte=end
    ).select_related("speaker")
    for t in talks:
        row = _talk_row(t)
        # A talk opens its full details on the NeuroSync page (MW 2026-11-27).
        who = f"{t.speaker.full_name}" + (f", {row['dept']}" if row.get("dept") else "")
        ev.append(
            [row["day"].isoformat(), row["chip_time"], "ns", t.title, None, ns_url]
            + [row["time"], "Leadership Room 127", f"NeuroSync talk by {who}."]
        )
    for p in ReportingPeriod.objects.filter(status="open"):
        d = timezone.localtime(p.due_at).date()
        if start <= d <= end:
            ev.append(
                [
                    d.isoformat(),
                    "All day",
                    "due",
                    f"{p.name} reporting due",
                    None,
                    reverse("portal:tasks"),
                    f"Due by {timezone.localtime(p.due_at):%-I:%M %p}".replace(
                        "AM", "a.m."
                    ).replace("PM", "p.m."),
                    "",
                    "Your surveys and reports for this reporting session are due. My tasks lists what is left.",
                ]
            )
    fund_url = reverse("portal:funding")
    seen = set()
    for r in picked + funding.for_everyone(today):
        o = r["o"]
        if o.pk in seen or not o.deadline or not (start <= o.deadline <= end):
            continue
        seen.add(o.pk)
        ev.append(
            [o.deadline.isoformat(), "All day", "due", f"Deadline: {o.name}", None, fund_url]
            + [
                "",
                "",
                "A funding opportunity on the Funding page. Its details and how to apply are there.",
            ]
        )
    for e in funding.upcoming_events(today):
        if start <= e.starts_on <= end:
            ev.append(
                [
                    e.starts_on.isoformat(),
                    e.time_text or "All day",
                    "ctr",
                    e.title,
                    e.ends_on.isoformat() if e.ends_on and e.ends_on != e.starts_on else None,
                    e.url or fund_url,
                    e.time_text,
                    e.place,
                    " ".join(
                        x
                        for x in [e.summary.strip(), f"Hosted by {e.host}." if e.host else ""]
                        if x
                    )[:600],
                ]
            )
    # Center events from the Calendar page (MW 2026-11-27)
    from apps.events.models import CenterEvent

    events_url = reverse("portal:hub_events")
    for e in (
        CenterEvent.objects.filter(status=CenterEvent.Status.PUBLISHED, day__lte=end)
        .exclude(end_day__lt=start)
        .exclude(end_day__isnull=True, day__lt=start)
    ):
        ev.append(
            [
                e.day.isoformat(),
                _clock(e.starts) if e.starts else "All day",
                "ctr",
                e.title,
                e.end_day.isoformat() if e.end_day and e.end_day != e.day else None,
                e.url or events_url,
                (
                    f"{_clock(e.starts)} to {_clock(e.ends)}"
                    if e.starts and e.ends
                    else (_clock(e.starts) if e.starts else "")
                ),
                e.place,
                e.details.strip()[:600],
            ]
        )
    ev.sort(key=lambda x: (x[0], x[1]))
    kinds = sorted({x[2] for x in ev}, key=["ns", "ctr", "due", "you", "cam"].index)
    upcoming_due = [x for x in ev if x[2] == "due" and x[0] >= today.isoformat()]
    nm = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    next_month = [x for x in ev if x[0][:7] == nm.isoformat()[:7]][:2]
    return {
        "data": {
            "today": today.isoformat(),
            "min": start.isoformat(),
            "max": end.isoformat(),
            "events": ev,
            "breaks": [],
        },
        "kinds": kinds,
        "next_due": (
            {
                "date": date.fromisoformat(upcoming_due[0][0]),
                "title": upcoming_due[0][3],
                "url": upcoming_due[0][5],
            }
            if upcoming_due
            else None
        ),
        "next_month_name": f"{nm:%B}",
        "next_month": [
            {"date": date.fromisoformat(x[0]), "title": x[3], "time": x[1], "url": x[5]}
            for x in next_month
        ],
    }


def guide_year(today):
    """The guides' "grant year at a glance", worked out from today's date (MW 2026-12-01: it was typed in).

    The grant year runs June 1 to May 31. Returns the week number, today's place on the line, and the shaded
    spans for reporting: from the real reporting sessions where they exist, and the usual weeks otherwise.
    """
    y = today.year if (today.month, today.day) >= (6, 1) else today.year - 1
    start, end = date(y, 6, 1), date(y + 1, 5, 31)
    length = (end - start).days + 1
    days = (today - start).days

    def pct(d):
        return round(max(0, min(length, (d - start).days)) * 100 / length, 2)

    spans = []
    periods = ReportingPeriod.objects.exclude(status="draft").filter(
        opens_at__date__lte=end, due_at__date__gte=start
    )
    for p in periods:
        a = timezone.localtime(p.opens_at).date()
        b = timezone.localtime(p.due_at).date()
        spans.append({"left": pct(a), "width": max(0.8, round(pct(b) - pct(a), 2)), "mid": a})
    # the usual weeks, where no session is set up yet: three weeks in November, mid-April to early May
    for a, b in ((date(y, 11, 9), date(y, 11, 30)), (date(y + 1, 4, 13), date(y + 1, 5, 4))):
        if not any(abs((x["mid"] - a).days) <= 45 for x in spans):
            spans.append({"left": pct(a), "width": round(pct(b) - pct(a), 2), "mid": a})
    return {
        "start": start,
        "end": end,
        "week": min(52, days // 7 + 1),
        "today": today,
        "today_pct": pct(today),
        "spans": sorted(spans, key=lambda x: x["left"]),
    }


def your_week(today, rep, center, picked, ns, cal, first_month=None, ids_missing=None):
    """The "Your week" cards on Home, most urgent first (MW 2026-12-01, as in the Member Hub design).

    Each card gets an order: the number of days until it is due or happens, so the soonest comes first, left to
    right. When fewer than three cards apply, the next NeuroSync talk and the next Center event fill in, so the
    strip doesn't sit half empty.
    """
    match = picked[0] if picked else None
    nxt = ns["next"]
    ns_days = (nxt["day"] - today).days if nxt else None
    ns_soon = nxt if nxt and ns_days <= 7 else None
    order = {}
    if rep:
        order["rep"] = rep["days"] if rep["todo"] else 900
    if center:
        order["center"] = center["days"]
    if match:
        order["match"] = match["days"] if match["days"] is not None else 800
    if ns_soon:
        order["ns"] = ns_days
    ns_card = ns_soon
    ev_next = None
    if len(order) < 3 and nxt and not ns_soon:
        ns_card = nxt
        order["ns"] = ns_days
    if len(order) < 3:
        t = today.isoformat()
        row = next((x for x in cal["data"]["events"] if x[2] == "ctr" and x[0] >= t), None)
        if row:
            day = date.fromisoformat(row[0])
            ev_next = {
                "title": row[3],
                "url": row[5],
                "time": row[6],
                "where": row[7],
                "day_words": _wmd(day),
            }
            order["ev"] = (day - today).days
    # A new project leader's first months (MW 2026-12-01): "Your first month" lives on the Project leader guide,
    # and this card brings them to it. first_month is the number of days since their award started.
    if first_month is not None:
        order["first"] = max(0, 30 - first_month)
    # Still fewer than three (MW 2026-12-01: "weren't you going to add a third item"): the next deadline on the
    # calendar, then the profile's research interests, which the CNAP team uses to pick funding and speakers.
    due_next = None
    if len(order) < 3:
        t = today.isoformat()
        row = next(
            (x for x in cal["data"]["events"] if x[2] == "due" and x[0] >= t),
            None,
        )
        if row:
            day = date.fromisoformat(row[0])
            title = row[3]
            if title.lower().startswith("deadline:"):
                title = title.split(":", 1)[1].strip()
            due_next = {"title": title, "url": row[5], "day_words": _wmd(day)}
            order["due"] = (day - today).days
    # IDs NIH reporting needs and the Hub doesn't have (MW 2026-12-16): a card until they're on Profile.
    if ids_missing:
        order["ids"] = 400
    if len(order) < 3:
        order["interests"] = 1000
    # ties keep the listed order; the intro column always comes first (the template draws it before these)
    keys = sorted(order, key=lambda k: order[k])
    return {
        "rep": rep,
        "center": center,
        "match": match,
        "ns_soon": ns_soon,
        "ns_card": ns_card,
        "ev_next": ev_next,
        "due_next": due_next,
        "wk": keys,
    }


def build(request):
    user = request.user
    person = user.person
    now = timezone.localtime()
    today = now.date()
    rels = list(
        person.current_relationships().select_related("relationship_type", "core", "project")
    )
    rep = reporting(person)
    picked = _funding_rows(person, today)
    ns = neurosync()
    cal = calendar(person, today, funding.picked_for(person, today))
    # The grant year from the date (MW 2026-12-16): it starts June 1, as everywhere else in the Hub. Reporting
    # session labels can run ahead (a session set up for next year), so Home no longer reads the year from them.
    grant_year = rppr.current_year(today)
    is_admin = access.can_view_admin(user)
    roles = role_lines(person, rels)
    if not roles and is_admin:
        roles = [access.admin_label(user)]
    starts = [
        r.effective_from
        for r in rels
        if r.relationship_type.code in LED_CODES and 0 <= (today - r.effective_from).days <= 120
    ]
    first_month = (today - max(starts)).days if starts else None
    ids_missing = missing_ids(person, rels)
    week = your_week(
        today,
        rep,
        center_reporting() if is_admin else None,
        picked,
        ns,
        cal,
        first_month,
        ids_missing,
    )
    return {
        **week,
        "person": person,
        "greeting": "Good morning"
        if now.hour < 12
        else "Good afternoon"
        if now.hour < 17
        else "Good evening",
        "date_line": f"{now:%A}, {now:%B} {now.day} · Grant Year {grant_year}",
        "initials": (person.first_name[:1] + person.last_name[:1]).upper(),
        "roles": roles,
        "rep": rep,
        "picked": picked[:3],
        "picked_more": max(0, len(picked) - 3),
        "picked_new": sum(1 for r in picked if r["is_new"]),
        "news": [{"n": n, "first": _first_sentence(n.summary)} for n in funding.news(limit=3)],
        "ns_where": NEUROSYNC_WHERE,
        "ns": ns,
        "cal": cal,
        "cores": list(Core.objects.filter(is_active=True)),
        "is_admin": is_admin,
        "mentors_others": any(r.relationship_type.code in MENTOR_CODES for r in rels),
        "leads_project": any(r.relationship_type.code in LED_CODES for r in rels),
        "ids_missing": ids_missing,
        # One-time welcome for new people (MW 2026-12-16): never while an administrator views as someone.
        "welcome": person.welcomed_at is None and not getattr(request, "viewing_as", None),
    }


def missing_ids(person, rels):
    """The NIH IDs this person's roles call for and the Hub doesn't have yet, as their names."""
    from apps.people.services import SENIOR_KEY_TYPES

    codes = {r.relationship_type.code for r in rels}
    out = []
    if codes & set(rppr.D1_CATEGORY) and not person.era_commons_id:
        out.append("eRA Commons ID")
    if codes & set(SENIOR_KEY_TYPES) and not person.orcid:
        out.append("ORCID iD")
    return out


def chrome(request):
    """The Hub header's context for pages other than the homepage: the person, initials, first role,
    open reporting count, and administrator link. Reads records only (MW 2026-11-14)."""
    user = request.user
    person = user.person
    rels = list(
        person.current_relationships().select_related("relationship_type", "core", "project")
    )
    is_admin = access.can_view_admin(user)
    roles = role_lines(person, rels)
    if not roles and is_admin:
        roles = [access.admin_label(user)]
    return {
        "person": person,
        "initials": (person.first_name[:1] + person.last_name[:1]).upper(),
        "roles": roles,
        "rep": reporting(person),
        "is_admin": is_admin,
    }
