"""Who a completion number covers (MW 2026-11-28, option 2; on Results too, MW 2026-11-29).

Click a number on the dashboard or on Results, and the names open right under that row. Names follow the
dashboard's rule (can_see_names_on_dashboard): anyone who may read a form's answers with names sees who
received it, who finished, who hasn't yet, and who opted out. Someone who sees a survey only without names
(the Directors, for the core, NeuroSync and Team Science surveys) sees who received it, but not who finished
or opted out, since that would tie names to those surveys (decisions.md, 2026-10-22 and 2026-10-24).
"""

from apps.common.enums import COMPLETE_STATUSES, AssignmentStatus
from apps.reporting.access import can_see_names_on_dashboard
from apps.reporting.models import Assignment


def lists(user, period, forms):
    """{form pk: {"assigned", "done", "notdone", "optout", "named"}}; the last three are None without names."""
    forms = list(forms)
    raw = {fd.pk: {"assigned": [], "done": [], "notdone": [], "optout": []} for fd in forms}
    for fid, status, first, last in (
        Assignment.objects.filter(reporting_period=period, form_definition__in=forms)
        .exclude(status=AssignmentStatus.EXEMPT)
        .order_by("person__last_name", "person__first_name")
        .values_list("form_definition_id", "status", "person__first_name", "person__last_name")
    ):
        r = raw[fid]
        name = f"{first} {last}".strip()
        r["assigned"].append(name)
        if status in COMPLETE_STATUSES:
            r["done"].append(name)
        else:
            r["notdone"].append(name)
        if status == AssignmentStatus.COMPLETED_OPT_OUT:
            r["optout"].append(name)
    out = {}
    for fd in forms:
        named = can_see_names_on_dashboard(user, fd)
        r = raw[fd.pk]
        out[fd.pk] = {
            "assigned": r["assigned"],
            "done": r["done"] if named else None,
            "notdone": r["notdone"] if named else None,
            "optout": r["optout"] if named else None,
            "named": named,
        }
    return out
