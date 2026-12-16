"""People, CNAP relationships, projects and cores (Milestone 2)."""

from django.conf import settings
from django.contrib import messages
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.accounts import access, admin_access, signin, viewas
from apps.accounts.models import User
from apps.audit.models import AuditLog, record_event
from apps.people import services
from apps.people.models import Core, Person, PersonEmail, PersonRelationship, Project

from ..decorators import admin_view, manage_action, manage_page
from ..forms import (
    EmailForm,
    EndForm,
    HandoffForm,
    PersonEditForm,
    PersonForm,
    ProjectForm,
    RelationshipForm,
    RosterUploadForm,
)


def _current_rels_prefetch():
    today = timezone.localdate()
    return Prefetch(
        "relationships",
        queryset=PersonRelationship.objects.filter(effective_from__lte=today)
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today))
        .select_related("relationship_type", "project", "core"),
        to_attr="current_rels",
    )


@admin_view
def people(request):
    """One list of everyone, with filters that combine (MW 2026-12-16: "one list with different filters"):
    CNAP membership, institution, sign-in, and whether the person holds any current role."""
    today = timezone.localdate()
    q = request.GET.get("q", "").strip()
    f = {k: request.GET.get(k, "") for k in ("member", "inst", "signin", "roles")}
    # Old single "Show" links keep working.
    show = request.GET.get("show", "")
    if show == "roster":
        f["member"] = "active"
    elif show == "external":
        f["inst"] = "outside"
    elif show == "none":
        f["roles"] = "none"
    qs = (
        Person.objects.active()
        .select_related("user")
        .prefetch_related(_current_rels_prefetch(), "emails")
    )
    if q:
        qs = qs.filter(
            Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(emails__email__icontains=q)
            | Q(institution__icontains=q)
        ).distinct()
    ever_member = set(
        PersonRelationship.objects.filter(
            relationship_type__code="cnap_member", effective_from__lte=today
        ).values_list("person_id", flat=True)
    )
    member_until = dict(
        PersonRelationship.objects.filter(
            relationship_type__code="cnap_member", effective_to__lt=today
        )
        .order_by("effective_to")
        .values_list("person_id", "effective_to")
    )
    off_since = {}
    for uid, at in (
        AuditLog.objects.filter(entity_type="accounts.User", new_value__is_enabled=False)
        .order_by("at")
        .values_list("entity_id", "at")
    ):
        off_since[uid] = timezone.localtime(at).date()
    rows = []
    for p in qs:
        codes = {r.relationship_type.code for r in p.current_rels}
        external = services.is_external(p)
        member = (
            "active" if "cnap_member" in codes else ("former" if p.pk in ever_member else "never")
        )
        try:
            user = p.user
        except User.DoesNotExist:
            user = None
        if user is None:
            signin = "none"
        elif user.is_enabled and p.is_active:
            signin = "on"
        else:
            signin = "off"
        if f["member"] and member != f["member"]:
            continue
        if f["inst"] == "outside" and not external or f["inst"] == "kstate" and external:
            continue
        if f["signin"] and signin != f["signin"]:
            continue
        if f["roles"] == "none" and codes - {"cnap_member"}:
            continue
        if f["roles"] == "some" and not codes - {"cnap_member"}:
            continue
        # one column per kind of relationship, so each can be sorted (MW 2026-11-03)
        kinds = {
            "lead": ("project_leader", "pilot_awardee", "pd_pi", "associate_director"),
            "mentor": ("primary_mentor", "pilot_mentor"),
            "core": ("core_director", "core_staff", "core_user"),
            "other": (
                "project_staff",
                "project_student",
                "collaborator",
                "student_trainee",
                "event_participant",
                "osc",
            ),
        }
        cols = {k: [] for k in kinds}
        for r in p.current_rels:
            for k, codes_ in kinds.items():
                if r.relationship_type.code in codes_:
                    cols[k].append(r)
        rows.append(
            {
                "person": p,
                "roles": [r for r in p.current_rels if r.relationship_type.code != "cnap_member"],
                "cols": cols,
                "member": member,
                "member_until": member_until.get(p.pk),
                "on_roster": member == "active",
                "external": external,
                "signin": signin,
                "last_login": timezone.localtime(user.last_login).date()
                if user and user.last_login
                else None,
                "off_since": off_since.get(user.pk) if user else None,
                "email": next((e.email for e in p.emails.all() if e.is_primary), ""),
            }
        )
    return render(
        request,
        "manage/people.html",
        {"rows": rows, "q": q, "f": f, "filtered": any(f.values()) or bool(q)},
    )


@manage_page
def person_new(request):
    form = PersonForm(request.POST or None, initial={"institution": services.KSU_INSTITUTION})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            person = services.create_person(
                request.user,
                first_name=d["first_name"],
                last_name=d["last_name"],
                email=d["email"],
                institution=d["institution"],
                department=d["department"],
                position_title=d["position_title"],
                center_roles=d["center_roles"],
                center_role_other=d["center_role_other"],
                notes=d["notes"],
            )
        except services.RelationshipError as exc:
            form.add_error(None, str(exc))
        else:
            if request.POST.get("roster"):
                services.add_to_roster(request.user, person)
            messages.success(request, f"{person} added. Give them CNAP relationships below.")
            # ?added=1 shows "Add another person" on their page (MW 2026-12-15)
            return redirect(f"{reverse('manage:person', args=[person.pk])}?added=1")
    return render(
        request, "manage/person_new.html", {"form": form, "upload_form": RosterUploadForm()}
    )


@admin_view
def person(request, pk):
    p = get_object_or_404(Person, pk=pk)
    rels = p.relationships.select_related("relationship_type", "project", "core").order_by(
        "effective_to", "-effective_from"
    )
    current = [r for r in rels if r.effective_to is None or r.effective_to >= timezone.localdate()]
    past = [r for r in rels if r not in current]
    rel_form = RelationshipForm(initial={"start": timezone.localdate()})
    handoff_rel = None
    if request.GET.get("handoff"):
        handoff_rel = get_object_or_404(PersonRelationship, pk=request.GET["handoff"], person=p)
    ctx = {
        "p": p,
        "current": current,
        "past": past,
        "emails": p.emails.order_by("-is_primary", "email"),
        "rel_form": rel_form,
        "email_form": EmailForm(),
        "edit_form": PersonEditForm(instance=p),
        "handoff_rel": handoff_rel,
        "handoff_form": HandoffForm(initial={"start": timezone.localdate()}),
        "end_form": EndForm(initial={"end": timezone.localdate()}),
        "external": services.is_external(p),
        "sso_enabled": settings.SSO_ENABLED,
        "just_added": request.GET.get("added") == "1" and access.can_manage(request.user),
        "on_roster": services.is_on_roster(p),
        "ask_signin_off": request.GET.get("ended") == "1"
        and not services.is_on_roster(p)
        and User.objects.filter(person=p, is_enabled=True).exists(),
        "link_refusal": signin.link_refusal(p),
        "admin_level": admin_access.level_of(getattr(p, "user", None)),
        "user_account": getattr(p, "user", None),
        "can_view_as": bool(getattr(p, "user", None)) and viewas.may_view_as(request.user, p.user),
        "assignments": p.assignments.select_related(
            "form_definition", "reporting_period", "project", "core"
        ).order_by("-reporting_period__display_order")[:30]
        if access.can_read_identified_surveys(request.user)
        else None,
        "history": AuditLog.objects.filter(entity_type="people.Person", entity_id=p.pk)[:10],
    }
    from .outcomes import person_outcomes

    ctx["outcomes"] = person_outcomes(p)
    from apps.outcomes import rppr

    ctx["efforts"] = p.efforts.order_by("-grant_year")
    ctx["cur_gy"] = rppr.current_year()
    ctx["docs"] = _doc_suggestions(request.user, p)
    ctx["person_docs"] = p.documents.select_related("file")
    from apps.outcomes.models import (  # the Funding panel (MW 2026-11-10)
        FundingMatch,
        FundingOpportunity,
    )

    ctx["funding_matches"] = (
        FundingMatch.objects.filter(person=p)
        .select_related("opportunity")
        .order_by("ended_at", "opportunity__name")
    )
    taken = [m.opportunity_id for m in ctx["funding_matches"] if not m.ended_at]
    ctx["funding_opps"] = FundingOpportunity.objects.active().exclude(pk__in=taken).order_by("name")
    return render(request, "manage/person.html", ctx)


def _doc_suggestions(user, p):
    """What their latest SciENcv biosketch and Current and Pending say, for the evaluator to use or ignore."""
    from apps.admin_center.views.outcomes import _identified
    from apps.outcomes import sciencv

    if not _identified(user, "nih_documents"):
        return None
    docs = sciencv.latest_for(p)
    if not docs:
        return None
    bio = docs.get("biosketch", {}).get("info", {})
    cp = docs.get("current_pending", {}).get("info", {})
    orcid = bio.get("orcid") or cp.get("orcid") or ""
    degrees = ", ".join(bio.get("degrees", []))
    from apps.outcomes import rppr

    gy = rppr.current_year()
    sp = (
        sciencv.spans(cp.get("cnap_start"), cp.get("cnap_end"), cp.get("cnap_months"))
        if cp
        else None
    )
    return {
        "spans": sp,
        "gy": gy,
        "estimate": sciencv.budget_year_estimate(sp, gy),
        "estimate_prev": sciencv.budget_year_estimate(sp, gy - 1),
        "bio": docs.get("biosketch"),
        "cp": docs.get("current_pending"),
        "degrees": degrees,
        "degrees_new": bool(degrees) and degrees != p.degrees,
        "orcid": orcid,
        "orcid_new": bool(orcid) and not p.orcid,
        "orcid_differs": bool(orcid and p.orcid and orcid != p.orcid),
        "bio_msg": sciencv.message("biosketch", bio) if bio else "",
        "cp_msg": sciencv.message("current_pending", cp) if cp else "",
    }


@manage_action
def person_apply_docs(request, pk):
    """Copy degrees and/or an ORCID iD read from their SciENcv PDFs onto the person (the evaluator chose to)."""
    from apps.people.services import normalize_orcid

    p = get_object_or_404(Person, pk=pk)
    fields = {}
    if request.POST.get("degrees"):
        fields["degrees"] = request.POST["degrees"][:100]
    if request.POST.get("orcid"):
        try:
            fields["orcid"] = normalize_orcid(request.POST["orcid"])
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("manage:person", pk)
    if fields:
        services.update_person(request.user, p, **fields)
        messages.success(request, "Saved from their NIH documents.")
    return redirect("manage:person", pk)


@manage_action
def person_effort(request, pk):
    p = get_object_or_404(Person, pk=pk)
    try:
        gy = int(request.POST.get("grant_year", ""))
        services.set_effort(
            request.user,
            p,
            gy,
            request.POST.get("calendar_months", ""),
            academic=request.POST.get("academic_months", ""),
            summer=request.POST.get("summer_months", ""),
        )
    except ValueError as exc:
        messages.error(request, str(exc) if "month" in str(exc) else "Choose a budget year.")
    else:
        messages.success(request, f"Months saved for Year {gy}.")
    return redirect("manage:person", pk)


@manage_action
def person_edit(request, pk):
    p = get_object_or_404(Person, pk=pk)
    form = PersonEditForm(request.POST, instance=Person.objects.get(pk=pk))
    if form.is_valid():
        services.update_person(request.user, p, **form.cleaned_data)
        messages.success(request, "Saved.")
    else:
        messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
    return redirect("manage:person", pk)


@manage_action
def person_email_add(request, pk):
    p = get_object_or_404(Person, pk=pk)
    form = EmailForm(request.POST)
    if form.is_valid():
        try:
            services.add_email(
                request.user,
                p,
                form.cleaned_data["email"],
                make_primary=form.cleaned_data["make_primary"],
            )
            messages.success(request, "Email added.")
        except services.RelationshipError as exc:
            messages.error(request, str(exc))
    else:
        messages.error(request, "Enter a valid email address.")
    return redirect("manage:person", pk)


@manage_action
def person_email_remove(request, pk, email_pk):
    p = get_object_or_404(Person, pk=pk)
    row = get_object_or_404(PersonEmail, pk=email_pk, person=p)
    services.remove_email(request.user, p, row)
    messages.success(request, f"Removed {row.email}.")
    return redirect("manage:person", pk)


@manage_action
def person_email_primary(request, pk, email_pk):
    p = get_object_or_404(Person, pk=pk)
    row = get_object_or_404(PersonEmail, pk=email_pk, person=p)
    p.emails.filter(is_primary=True).update(is_primary=False)
    row.is_primary = True
    row.save(update_fields=["is_primary", "updated_at"])
    record_event(request.user, AuditLog.Action.UPDATE, p, new={"primary_email": row.email})
    messages.success(request, f"{row.email} is now the main address.")
    return redirect("manage:person", pk)


def _caught_up(request, person):
    """Add any forms a new role calls for in an open reporting session, and say so (MW 2026-11-24)."""
    from apps.reporting.services.assignments import catch_up

    n = catch_up(person, request.user)
    if n:
        messages.info(
            request,
            f"{n} new survey{'s' if n != 1 else ''} or report{'s' if n != 1 else ''} "
            f"{'were' if n != 1 else 'was'} added to {person}’s open reporting session.",
        )


@manage_action
def relationship_add(request, pk):
    p = get_object_or_404(Person, pk=pk)
    form = RelationshipForm(request.POST)
    if not form.is_valid():
        messages.error(
            request,
            " ".join(e for errs in form.errors.values() for e in errs)
            if "notes" in form.errors
            else "Choose a relationship and a start date.",
        )
        return redirect("manage:person", pk)
    d = form.cleaned_data
    try:
        rel = services.add_relationship(
            request.user,
            p,
            d["relationship_type"],
            project=d.get("project"),
            core=d.get("core"),
            start=d["start"],
            notes=(d.get("notes") or "").strip() if d["relationship_type"].code == "other" else "",
        )
        messages.success(request, f"Added {rel.relationship_type.name}.")
        _caught_up(request, p)
        from .. import quality

        if quality.director_and_leader(max(d["start"], timezone.localdate()), person=p).exists():
            messages.warning(
                request,
                f"{p} is now both a core director and a project leader (RPL or PPL). "
                "A core director normally isn’t also an RPL or PPL. Check that this is right.",
            )
    except services.RelationshipError as exc:
        messages.error(request, str(exc))
    return redirect("manage:person", pk)


@manage_action
def relationship_end(request, pk, rel_pk):
    rel = get_object_or_404(PersonRelationship, pk=rel_pk, person_id=pk)
    form = EndForm(request.POST)
    end = form.cleaned_data["end"] if form.is_valid() else None
    try:
        services.end_relationship(request.user, rel, end=end)
        messages.success(request, f"Ended {rel.relationship_type.name}. The record is kept.")
    except services.RelationshipError as exc:
        messages.error(request, str(exc))
    return redirect("manage:person", pk)


@manage_action
def relationship_handoff(request, pk, rel_pk):
    rel = get_object_or_404(PersonRelationship, pk=rel_pk, person_id=pk)
    form = HandoffForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose the new holder and the date they start.")
        return redirect("manage:person", pk)
    try:
        new = services.hand_off(
            request.user, rel, form.cleaned_data["new_person"], start=form.cleaned_data["start"]
        )
        messages.success(request, f"Handed off to {new.person}.")
        _caught_up(request, new.person)
    except services.RelationshipError as exc:
        messages.error(request, str(exc))
    return redirect("manage:person", pk)


@manage_action
def person_roster(request, pk):
    p = get_object_or_404(Person, pk=pk)
    try:
        if request.POST.get("action") == "remove":
            services.remove_from_roster(request.user, p)
            messages.success(
                request, f"{p}’s CNAP membership has ended. Their records and other roles stay."
            )
            user = User.objects.filter(person=p).first()
            if user and user.is_enabled and user != request.user:
                return redirect(reverse("manage:person", args=[pk]) + "?ended=1")
        else:
            services.add_to_roster(request.user, p)
            messages.success(request, f"{p} is now an active CNAP member.")
            _caught_up(request, p)
    except services.RelationshipError as exc:
        messages.error(request, str(exc))
    nxt = request.POST.get("next", "")
    if nxt.startswith("/manage/"):
        return redirect(nxt)
    return redirect("manage:person", pk)


# ---------------------------------------------------------------- projects and cores


def _current_gy(today):
    """The current grant year: Year 10 runs June 1, 2026 - May 31, 2027."""
    return today.year - 2016 if today.month >= 6 else today.year - 2017


def _people_detail(rels, gy):
    """Per person: role, eRA Commons ID, ORCID iD, and Year-`gy` effort — the D.1 inputs (MW 2026-11-03)."""
    from apps.people.models import PersonEffort

    effort_by = {
        e.person_id: e
        for e in PersonEffort.objects.filter(
            grant_year=gy, person_id__in={r.person_id for r in rels}
        )
    }
    out = []
    for r in rels:
        e = effort_by.get(r.person_id)
        if e is None:
            months = "no effort entered"
        elif e.calendar_months is not None:
            months = f"{e.calendar_months} calendar months"
        else:
            parts = []
            if e.academic_months is not None:
                parts.append(f"{e.academic_months} academic")
            if e.summer_months is not None:
                parts.append(f"{e.summer_months} summer")
            months = (" and ".join(parts) + " months") if parts else "no effort entered"
        out.append(
            {
                "person": r.person,
                "role": r.relationship_type.name,
                "eid": r.person.era_commons_id or "",
                "orcid": r.person.orcid or "",
                "months": months,
            }
        )
    return out


@admin_view
def projects(request):
    today = timezone.localdate()
    gy = _current_gy(today)

    def _people(rels):
        return _people_detail(list(rels), gy)

    current = Q(relationships__effective_to__isnull=True) | Q(
        relationships__effective_to__gte=today
    )
    projs = (
        Project.objects.active()
        .annotate(people_n=Count("relationships__person", filter=current, distinct=True))
        .order_by("-is_active", "kind", "title")
    )
    rows = []
    for pr in projs:
        rels = (
            pr.relationships.filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today))
            .select_related("person", "relationship_type")
            .order_by("relationship_type__sort_order")
        )
        rows.append(
            {
                "project": pr,
                "leaders": [
                    r
                    for r in rels
                    if r.relationship_type.code in ("project_leader", "pilot_awardee")
                ],
                "mentors": [
                    r
                    for r in rels
                    if r.relationship_type.code in ("primary_mentor", "pilot_mentor")
                ],
                "others": [
                    r
                    for r in rels
                    if r.relationship_type.code
                    not in ("project_leader", "pilot_awardee", "primary_mentor", "pilot_mentor")
                ],
                "people": _people(rels),
            }
        )
    cores = []
    for c in Core.objects.active():
        rels = (
            c.relationships.filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today))
            .select_related("person", "relationship_type")
            .order_by("relationship_type__sort_order", "person__last_name")
        )
        cores.append(
            {
                "core": c,
                "directors": [r for r in rels if r.relationship_type.code == "core_director"],
                "staff": [r for r in rels if r.relationship_type.code == "core_staff"],
                "users": [r for r in rels if r.relationship_type.code == "core_user"],
                "people": _people(rels),
            }
        )
    return render(request, "manage/projects.html", {"rows": rows, "cores": cores, "gy": gy})


@manage_action
def core_rrid(request, pk):
    """Set a core's RRID (MW 2026-10-28). Users are asked whether their paper cited it."""
    core = get_object_or_404(Core, pk=pk)
    try:
        rrid = services.normalize_rrid(request.POST.get("rrid", ""))
    except ValueError as exc:
        messages.error(request, f"{core.name}: {exc}")
        return redirect(reverse("manage:projects") + "#cores")
    clash = Core.objects.exclude(pk=core.pk).filter(rrid=rrid).first() if rrid else None
    if clash:
        messages.error(
            request, f"{rrid} is already saved for {clash.name}. Each core has its own RRID."
        )
        return redirect(reverse("manage:projects") + "#cores")
    old = core.rrid
    if rrid != old:
        core.rrid = rrid
        core.save(update_fields=["rrid", "updated_at"])
        record_event(
            request.user, AuditLog.Action.UPDATE, core, old={"rrid": old}, new={"rrid": rrid}
        )
    messages.success(
        request,
        f"{core.name}: RRID saved as {rrid}. People who add a paper that used this core will now be asked whether they cited it."
        if rrid
        else f"{core.name}: RRID removed. The question about it is hidden.",
    )
    return redirect(reverse("manage:projects") + "#cores")


@manage_page
def project_new(request):
    form = ProjectForm(request.POST or None, initial={"is_active": True})
    if request.method == "POST" and form.is_valid():
        pr = form.save()
        record_event(request.user, AuditLog.Action.CREATE, pr)
        messages.success(
            request, f"Added {pr.title}. Add its leader and mentor from their people pages."
        )
        return redirect("manage:project", pr.pk)
    return render(request, "manage/project_form.html", {"form": form, "new": True})


@admin_view
def project(request, pk):
    pr = get_object_or_404(Project, pk=pk)
    if request.method == "POST":
        if not access.can_manage(request.user):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        form = ProjectForm(request.POST, instance=pr)
        if form.is_valid():
            old_kind = Project.objects.get(pk=pk).kind
            if form.cleaned_data["kind"] != old_kind and pr.relationships.exists():
                form.add_error(
                    "kind",
                    "This project already has people attached, so the project’s type can’t change.",
                )
            else:
                form.save()
                record_event(
                    request.user,
                    AuditLog.Action.UPDATE,
                    pr,
                    new=form.cleaned_data
                    | {
                        "start_date": str(form.cleaned_data["start_date"]),
                        "end_date": str(form.cleaned_data["end_date"]),
                    },
                )
                messages.success(request, "Saved.")
                return redirect("manage:project", pk)
    else:
        form = ProjectForm(instance=pr)
    rels = pr.relationships.select_related("person", "relationship_type").order_by(
        "effective_to", "relationship_type__sort_order"
    )
    gy = _current_gy(timezone.localdate())
    return render(
        request,
        "manage/project_form.html",
        {
            "form": form,
            "project": pr,
            "rels": rels,
            "gy": gy,
            "people_detail": _people_detail([r for r in rels if not r.effective_to], gy),
        },
    )


@manage_action
def person_account(request, pk):
    """Turn a person's sign-in off or back on. Records are kept; open sessions end on their next page."""
    p = get_object_or_404(Person, pk=pk)
    user = getattr(p, "user", None)
    if user is None:
        messages.error(
            request,
            f"{p} has never signed in, so there's no account to turn off. To stop them, untick “Active” under "
            "Edit details: an inactive person can't use any sign-in link, including ones already sent.",
        )
    elif user == request.user:
        messages.error(request, "You can’t turn off your own sign-in.")
    else:
        enable = request.POST.get("enable") == "1"
        user.is_enabled = enable
        user.save(update_fields=["is_enabled"])
        if not enable:
            signin.cancel_unused(p)
        record_event(request.user, AuditLog.Action.UPDATE, user, new={"is_enabled": enable})
        messages.success(request, f"Sign-in turned {'back on' if enable else 'off'} for {p}.")
    return redirect("manage:person", pk)


@manage_action
def person_send_link(request, pk):
    """Email this person a fresh sign-in link (MW 2026-12-15)."""
    p = get_object_or_404(Person, pk=pk)
    sent, text = signin.send_link_for(p, request.user)
    (messages.success if sent else messages.error)(request, text)
    return redirect("manage:person", pk)


@manage_action
def person_send_set_password(request, pk):
    """Email an administrator a link to choose their own password (MW 2026-12-15)."""
    p = get_object_or_404(Person, pk=pk)
    sent, text = signin.send_set_password_for(p, request.user)
    (messages.success if sent else messages.error)(request, text)
    return redirect("manage:person", pk)


@manage_action
def person_admin_access(request, pk):
    """None, view only, or full administrator access (MW 2026-12-15)."""
    p = get_object_or_404(Person, pk=pk)
    changed, text = admin_access.set_level(p, request.POST.get("level", ""), request.user)
    (messages.success if changed else messages.error)(request, text)
    return redirect(reverse("manage:person", args=[pk]) + "#signin")


PERSON_DOC_TYPES = (".pdf", ".docx", ".doc")


@manage_action
def person_doc_add(request, pk):
    """Attach a document to a person's page, such as their signed Statement of Work (MW 2026-11-03)."""
    import hashlib
    from pathlib import Path

    from apps.people.models import PersonDocument
    from apps.reporting.models import File

    p = get_object_or_404(Person, pk=pk)
    title = request.POST.get("title", "").strip()[:200]
    excerpt = request.POST.get("excerpt", "").strip()
    up = request.FILES.get("file")
    if not title or not up:
        messages.error(request, "Give the document a title and choose a file.")
        return redirect("manage:person", pk=pk)
    if Path(up.name).suffix.lower() not in PERSON_DOC_TYPES or up.size > 20 * 1024 * 1024:
        messages.error(request, "Upload a PDF or Word file under 20 MB.")
        return redirect("manage:person", pk=pk)
    digest = hashlib.sha256(up.read()).hexdigest()
    up.seek(0)
    f = File(
        original_filename=Path(up.name).name[:255],
        content_type=getattr(up, "content_type", "") or "application/octet-stream",
        byte_size=up.size,
        sha256=digest,
        uploaded_by=request.user,
    )
    f.storage_key.save(Path(up.name).name, up, save=False)
    f.save()
    d = PersonDocument.objects.create(
        person=p, title=title, file=f, excerpt=excerpt, uploaded_by=request.user
    )
    record_event(request.user, AuditLog.Action.CREATE, d, new={"title": title})
    messages.success(
        request, f"“{title}” is now on this page, and visible to {p.first_name} on their profile."
    )
    return redirect("manage:person", pk=pk)


@manage_action
def person_doc_remove(request, pk, doc_pk):
    from apps.people.models import PersonDocument

    d = get_object_or_404(PersonDocument, pk=doc_pk, person_id=pk)
    record_event(request.user, AuditLog.Action.DELETE, d, old={"title": d.title})
    d.delete()
    messages.success(request, "The document was removed.")
    return redirect("manage:person", pk=pk)
