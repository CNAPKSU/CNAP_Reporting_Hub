"""Administrator access on a person's page (MW 2026-12-15): none, view only, or full.

- None: a member. Their own reporting and the Member Hub. Signs in with an emailed link.
- View only: the Center Leadership role. Opens every Administration screen, changes nothing.
- Full: the Administrator role. Opens and changes everything in Administration.

Reading confidential mentoring answers and named survey responses stays a separate, named grant
(analytics addendum, section D). This setting never adds or removes it.

Administrators sign in with a password, never an emailed link, so a person given access gets a sign-in
account if they have none, and any link session they have open ends on their next page (LinkSessionGuard).
Only a full Administrator can change this, never for themselves, and the Hub always keeps one full
Administrator. Every change goes in the person's audit log.
"""

from django.db import transaction

from apps.audit.models import AuditLog, record_event

from .models import ApplicationRole, User, UserRole

NONE, VIEW, FULL = "none", "view", "full"
LEVELS = (NONE, VIEW, FULL)
ROLE_FOR = {
    VIEW: ApplicationRole.Code.CENTER_LEADERSHIP,
    FULL: ApplicationRole.Code.ADMINISTRATOR,
}
ADMIN_CODES = tuple(ROLE_FOR.values())


def level_of(user):
    if user is None:
        return NONE
    codes = set(user.user_roles.values_list("role__code", flat=True))
    if ApplicationRole.Code.ADMINISTRATOR in codes:
        return FULL
    if ApplicationRole.Code.CENTER_LEADERSHIP in codes:
        return VIEW
    return NONE


def _full_admins():
    return User.objects.filter(
        user_roles__role__code=ApplicationRole.Code.ADMINISTRATOR, is_enabled=True, is_active=True
    ).distinct()


@transaction.atomic
def set_level(person, level, by):
    """Returns (changed, message)."""
    from . import signin

    if level not in LEVELS:
        return False, "Choose None, View only, or Full."
    user = getattr(person, "user", None)
    if user is not None and user == by:
        return (
            False,
            "You can’t change your own administrator access. Ask another full Administrator.",
        )
    before = level_of(user)
    if level == before:
        return False, f"{person} already has that access."
    if before == FULL and _full_admins().exclude(pk=user.pk).count() == 0:
        return False, "The Hub needs at least one full Administrator, so this one stays."
    if user is None:
        email = person.primary_email
        if not email:
            return False, f"{person} has no email on file. Add one under Email first."
        user = User(
            username=signin._username_for(email),
            email=email,
            first_name=person.first_name,
            last_name=person.last_name,
            person=person,
        )
        user.set_unusable_password()
        user.save()
        record_event(by, AuditLog.Action.CREATE, user, new={"created_by": "administrator access"})
    UserRole.objects.filter(user=user, role__code__in=ADMIN_CODES).delete()
    if level in ROLE_FOR:
        UserRole.objects.create(
            user=user, role=ApplicationRole.objects.get(code=ROLE_FOR[level]), granted_by=by
        )
    user.__dict__.pop("_role_code_cache", None)
    record_event(
        by,
        AuditLog.Action.UPDATE,
        person,
        new={"administrator_access": level},
        old={"administrator_access": before},
    )
    label = {
        NONE: "no administrator access",
        VIEW: "view-only administrator access",
        FULL: "full administrator access",
    }[level]
    text = f"{person} now has {label}."
    if level != NONE and not user.has_usable_password():
        text += " Administrators sign in with a password: send them a set-password link below."
    elif level == NONE:
        text += " They can sign in with an emailed link again."
    return True, text
