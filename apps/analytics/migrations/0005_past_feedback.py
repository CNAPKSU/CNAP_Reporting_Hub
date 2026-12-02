# Earlier feedback: past themes and comments by session (MW 2026-12-01)

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("analytics", "0004_home_link_counts"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PastFeedbackSession",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "group",
                    models.CharField(help_text="Survey group, such as team_science.", max_length=40),
                ),
                ("grant_year", models.PositiveSmallIntegerField()),
                ("year", models.PositiveSmallIntegerField()),
                (
                    "month",
                    models.PositiveSmallIntegerField(help_text="1 for January, 6 for June."),
                ),
                ("respondents", models.PositiveSmallIntegerField(blank=True, null=True)),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("report", "From the report"),
                            ("site_visit", "From the site-visit report"),
                            ("drafted", "Drafted from comments"),
                        ],
                        max_length=20,
                    ),
                ),
                ("source_file", models.CharField(blank=True, max_length=200)),
                ("note", models.TextField(blank=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                (
                    "approved_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "past_feedback_sessions",
                "ordering": ["-year", "-month"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("group", "year", "month"), name="past_feedback_one_per_session"
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="PastFeedbackTheme",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "kind",
                    models.CharField(
                        choices=[("well", "Working well"), ("suggestion", "Suggestions")],
                        max_length=12,
                    ),
                ),
                (
                    "topic",
                    models.CharField(
                        choices=[
                            ("admin_core", "Administrative Core"),
                            ("grant_writing", "Grant writing"),
                            ("communication", "Communication"),
                            ("meetings", "Meetings and events"),
                            ("reporting", "Piestar and reporting"),
                            ("funding", "Funding"),
                        ],
                        max_length=20,
                    ),
                ),
                ("text", models.TextField()),
                ("sort", models.PositiveSmallIntegerField(default=0)),
                (
                    "session",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="themes",
                        to="analytics.pastfeedbacksession",
                    ),
                ),
            ],
            options={"db_table": "past_feedback_themes", "ordering": ["sort"]},
        ),
        migrations.CreateModel(
            name="PastFeedbackComment",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "prompt",
                    models.CharField(
                        choices=[
                            ("well", "Functioning well"),
                            ("changes", "Changes"),
                            ("other", "Additional comments"),
                        ],
                        max_length=10,
                    ),
                ),
                ("text", models.TextField()),
                ("sort", models.PositiveSmallIntegerField(default=0)),
                (
                    "session",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="comments",
                        to="analytics.pastfeedbacksession",
                    ),
                ),
            ],
            options={"db_table": "past_feedback_comments", "ordering": ["sort"]},
        ),
    ]
