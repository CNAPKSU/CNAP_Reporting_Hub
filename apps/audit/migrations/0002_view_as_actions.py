from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="auditlog",
            name="action",
            field=models.CharField(
                choices=[
                    ("create", "Created"),
                    ("update", "Updated"),
                    ("archive", "Archived"),
                    ("unarchive", "Unarchived"),
                    ("status_change", "Status changed"),
                    ("submit", "Submitted"),
                    ("reopen", "Reopened"),
                    ("exempt", "Exempted"),
                    ("assign", "Assignments generated"),
                    ("import", "Roster import committed"),
                    ("activate_version", "Form version activated"),
                    ("correction", "Administrative correction"),
                    ("grant_permission", "Permission granted"),
                    ("revoke_permission", "Permission revoked"),
                    ("export", "Export produced"),
                    ("snapshot", "Reporting snapshot generated or finalized"),
                    ("login", "Login"),
                    ("view_as_start", "Started viewing the site as this person"),
                    ("view_as_stop", "Stopped viewing the site as this person"),
                ],
                max_length=32,
            ),
        ),
    ]
