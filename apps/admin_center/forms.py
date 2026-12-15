"""Forms for the administrator screens. Validation messages are written for MW."""

from django import forms

from apps.common.enums import ProjectKind
from apps.people.models import (
    CENTER_ROLES,
    Core,
    Person,
    Project,
    RelationshipType,
    clean_center_roles,
)

ROLE_OTHER_WIDGET = forms.TextInput(attrs={"placeholder": "Describe the role"})


class CenterRoleMixin(forms.Form):
    """Roles in the Center, as many as apply. Other needs its fill-in-the-blank."""

    center_roles = forms.MultipleChoiceField(
        label="Role in the Center",
        choices=CENTER_ROLES,
        required=False,
        help_text="Choose all that apply.",
    )

    def clean(self):
        d = super().clean()
        roles = clean_center_roles(d.get("center_roles"))
        other = (d.get("center_role_other") or "").strip()
        if "other" in roles and not other:
            self.add_error("center_role_other", "Describe the role, or untick Other.")
        d["center_roles"] = roles
        d["center_role_other"] = other if "other" in roles else ""
        return d


class PersonForm(CenterRoleMixin, forms.ModelForm):
    email = forms.EmailField(
        required=False,
        help_text="The person’s main email. The Hub sends their sign-in links and survey emails here.",
    )

    class Meta:
        model = Person
        fields = [
            "first_name",
            "last_name",
            "institution",
            "department",
            "position_title",
            "center_roles",
            "center_role_other",
            "notes",
        ]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
            "department": forms.TextInput(
                attrs={"placeholder": "For example: Psychological Sciences"}
            ),
            "position_title": forms.TextInput(
                attrs={"placeholder": "For example: Assistant Professor"}
            ),
            "center_role_other": ROLE_OTHER_WIDGET,
        }
        labels = {"center_role_other": "Role, if Other", "position_title": "Job title"}
        help_texts = {
            "institution": "Leave as Kansas State University for K-State members. Anyone else signs in by emailed link.",
            "position_title": "Their job at their institution, such as Assistant Professor or Research Associate. Their part in CNAP goes under Role in the Center.",
        }


class PersonEditForm(CenterRoleMixin, forms.ModelForm):
    class Meta:
        model = Person
        fields = [
            "first_name",
            "last_name",
            "institution",
            "department",
            "position_title",
            "center_roles",
            "center_role_other",
            "era_commons_id",
            "orcid",
            "senior_key",
            "degrees",
            "foreign_org",
            "foreign_country",
            "trainee_level",
            "is_active",
            "notes",
        ]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
            "department": forms.TextInput(
                attrs={"placeholder": "For example: Psychological Sciences"}
            ),
            "position_title": forms.TextInput(
                attrs={"placeholder": "For example: Assistant Professor"}
            ),
            "center_role_other": ROLE_OTHER_WIDGET,
            "senior_key": forms.Select(
                choices=[
                    ("unknown", "Automatic (PD/PI and RP Leaders)"),
                    ("true", "Yes"),
                    ("false", "No"),
                ]
            ),
        }
        labels = {
            "is_active": "Active (receives forms)",
            "center_role_other": "Role, if Other",
            "position_title": "Job title",
            "era_commons_id": "eRA Commons ID",
            "foreign_org": "Foreign organization(s)",
        }
        # Shown as an "i" bubble beside each label (MW 2026-12-01). Links for more go under the field (see FIELD_LINKS).
        help_texts = {
            "institution": "Where the person works. Anyone not at Kansas State University signs in by emailed link.",
            "position_title": "Their job at their institution, such as Assistant Professor or Research Associate. Their part in CNAP goes under Role in the Center.",
            "era_commons_id": "Their NIH eRA Commons user name. The Center lists it in the yearly NIH progress report (RPPR). K-State’s central research office creates it; people can’t create their own.",
            "orcid": "A free, permanent ID that links a researcher to their work. NIH requires one from everyone who submits a biosketch or Current and Pending (Other) Support.",
            "senior_key": "Whether NIH’s Notice of Award names this person as senior/key personnel. Automatic means yes for the PD/PI and research project leaders, and no for everyone else.",
            "degrees": "Their degrees, as NIH’s progress report (RPPR, section D.1) lists them. For example: BS, MA, PhD.",
            "foreign_org": "Only for someone based at an organization outside the United States. NIH’s progress report (RPPR, section D.1) lists it. Leave blank for K-State and other U.S. members.",
            "foreign_country": "The country of the foreign organization above. Leave blank if there is none.",
            "trainee_level": "Only for postdocs and students. NIH’s progress report (RPPR, section D.1) asks for each trainee’s career level.",
            "is_active": "Turn off to stop all surveys, reports, and reminders for this person. Their records stay.",
            "notes": "For the CNAP team only. The person never sees these notes.",
        }

    def clean_orcid(self):
        from apps.people.services import normalize_orcid

        try:
            return normalize_orcid(self.cleaned_data.get("orcid"))
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc


class EmailForm(forms.Form):
    email = forms.EmailField()
    make_primary = forms.BooleanField(required=False, label="Make this the main address")


class RelationshipForm(forms.Form):
    relationship_type = forms.ModelChoiceField(
        queryset=RelationshipType.objects.filter(is_active=True), label="Relationship"
    )
    project = forms.ModelChoiceField(
        queryset=Project.objects.active().filter(is_active=True), required=False
    )
    core = forms.ModelChoiceField(
        queryset=Core.objects.active().filter(is_active=True), required=False
    )
    start = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), label="Starts")
    notes = forms.CharField(
        required=False,
        max_length=300,
        label="If Other, what is it?",
        widget=forms.TextInput(
            attrs={"placeholder": "For example: External evaluator for the pilot program"}
        ),
    )

    def clean(self):
        d = super().clean()
        rt = d.get("relationship_type")
        if rt is not None and rt.code == "other" and not (d.get("notes") or "").strip():
            self.add_error("notes", "Please describe the relationship.")
        return d


class HandoffForm(forms.Form):
    new_person = forms.ModelChoiceField(queryset=Person.objects.active(), label="New holder")
    start = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), label="Starts")


class EndForm(forms.Form):
    end = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), label="Ends")


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["title", "kind", "start_date", "end_date", "is_active", "notes"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {"kind": "Type", "is_active": "Active"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["kind"].choices = [
            (ProjectKind.PRIMARY, "Research project (RPL)"),
            (ProjectKind.PILOT, "Pilot project (PPL)"),
        ]


class RosterUploadForm(forms.Form):
    file = forms.FileField(
        help_text="A .csv or .xlsx with columns for first name, last name, and email."
    )
