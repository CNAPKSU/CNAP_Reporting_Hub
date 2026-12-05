"""Links for the nine funding opportunities that had none, and the facts that changed when NIH reissued
their notices (MW 2026-12-05: "why doesn't this have a link to the actual announcement?").

Each page was opened and checked on December 5, 2026. A link is added only where the record has none, and
any other field changes only while it still holds the starting-list wording, so edits made on the site stay.
"""

import datetime

from django.db import migrations, models

CHECKED = datetime.date(2026, 12, 5)

# tracker_id: (link, link is a program page, {field: (starting-list wording, new wording)})
UPDATES = {
    "cofund": (
        "https://nigms.nih.gov/Research/DRCB/IDeA/Pages/IDeA-Co-funding",
        True,
        {},
    ),
    "mira": (
        "https://files.simpler.grants.gov/opportunities/9a4aeb2f-d0ac-403b-ac67-9d1fd24d9556/attachments/"
        "2037e87d-aae5-4621-8e37-b3fb158c3c26/PAR-27-032-Full-Announcement.pdf",
        False,
        {
            "deadline_text": (
                "Check the NIH Guide (the COBRE handbook lists PAR-26-121)",
                "February 3, 2027, then October 4, 2027 (PAR-27-032)",
            ),
        },
    ),
    "trailblazer": (
        "https://nibib.nih.gov/funding/trailblazer-r21-awards",
        True,
        {},
    ),
    "aarg": (
        "https://www.alz.org/research/for_researchers/grants/types-of-grants/aarg",
        True,
        {},
    ),
    "hfg": (
        "https://www.hfg.org/distinguished-scholars/",
        True,
        {},
    ),
    "sure": (
        "https://grants.nih.gov/grants/guide/pa-files/PAR-25-414.html",
        False,
        {
            "name": (
                "Support for Research Excellence (SuRE) R16 (PAR-24-144) and SuRE-First R16 (PAR-24-145)",
                "Support for Research Excellence (SuRE) R16 (PAR-25-414) and SuRE-First R16 (PAR-25-415)",
            ),
            "deadline_text": ("Check the NIH Guide", "May 28, 2027"),
        },
    ),
    "brespad": (
        "https://grants.nih.gov/grants/guide/pa-files/PAR-24-268.html",
        False,
        {},
    ),
    "s10": (
        "https://files.simpler.grants.gov/opportunities/b15b4cd0-da35-4c68-b71c-ae3501bbb2b9/attachments/"
        "009caf50-9c95-4fe1-8c1a-215a00f5effb/PAR-27-022-Full-Announcement.html",
        False,
        {
            "name": (
                "Shared Instrumentation (PAR-24-265) and High-End Instrumentation (PAR-24-264)",
                "Shared Instrumentation Grant program (PAR-27-022)",
            ),
            "deadline_text": ("Check the NIH Guide", "July 1, 2027"),
            "amount_text": (
                "At least $25,000 for shared instruments, and $75,000 to $2 million for high-end instruments",
                "$300,000 to $5 million, for one year",
            ),
        },
    ),
    "supp": (
        "https://simpler.grants.gov/opportunity/360368",
        False,
        {},
    ),
}


def forwards(apps, schema_editor):
    FundingOpportunity = apps.get_model("outcomes", "FundingOpportunity")
    for key, (url, program_page, changes) in UPDATES.items():
        for o in FundingOpportunity.objects.filter(tracker_id=key):
            touched = []
            if not o.url:
                o.url = url
                o.url_is_program_page = program_page
                touched += ["url", "url_is_program_page"]
            for field, (old, new) in changes.items():
                if getattr(o, field) == old:
                    setattr(o, field, new)
                    touched.append(field)
            if touched:
                o.checked_on = CHECKED
                o.save(update_fields=touched + ["checked_on"])


class Migration(migrations.Migration):
    dependencies = [
        ("outcomes", "0020_article_photos"),
    ]

    operations = [
        migrations.AddField(
            model_name="fundingopportunity",
            name="url_is_program_page",
            field=models.BooleanField(
                default=False,
                help_text="The link goes to a page about the program, not a funding announcement. "
                "The button then says Read about the program (MW 2026-12-05).",
            ),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
