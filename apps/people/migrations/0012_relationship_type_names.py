"""Relationship type names for trainees now include postdocs, and an "Other" type (MW 2026-12-01).

The seed command only creates missing types, so existing names are updated here once."""

from django.db import migrations

NAMES = {
    "student_trainee": "Student, postdoc, or trainee (center-level)",
    "project_student": "Student, postdoc, or trainee on a project",
}


def forward(apps, schema_editor):
    RelationshipType = apps.get_model("people", "RelationshipType")
    for code, name in NAMES.items():
        RelationshipType.objects.filter(code=code).update(name=name)
    if RelationshipType.objects.exists():
        RelationshipType.objects.get_or_create(
            code="other",
            defaults={
                "name": "Other (describe it below)",
                "context_kind": "none",
                "is_single_holder": False,
                "grants_rich_profile": False,
                "sort_order": 99,
            },
        )


def backward(apps, schema_editor):
    RelationshipType = apps.get_model("people", "RelationshipType")
    RelationshipType.objects.filter(code="student_trainee").update(name="Student / Trainee (center-level)")
    RelationshipType.objects.filter(code="project_student").update(name="Student / Trainee on a project")


class Migration(migrations.Migration):
    dependencies = [("people", "0011_center_role")]
    operations = [migrations.RunPython(forward, backward)]
