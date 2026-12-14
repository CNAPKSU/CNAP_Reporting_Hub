from django.urls import path

from apps.analytics import feedback_views

from . import clicks, hub_pages, photo_views, sitevisit_views, views
from . import funding_views as fv
from . import outcome_views as ov

app_name = "portal"

urlpatterns = [
    path(
        "results/earlier/<slug:group>/",
        feedback_views.earlier_feedback,
        name="earlier_feedback",
    ),
    path("tasks/", views.tasks, name="tasks"),
    path("tasks/<int:pk>/", views.form, name="form"),
    path("tasks/<int:pk>/preview/", views.preview, name="preview"),
    path("tasks/<int:pk>/print/", views.print_form, name="print_form"),
    path("tasks/<int:pk>/autosave/", views.autosave, name="autosave"),
    path("tasks/<int:pk>/sheet/<slug:section>/", views.sheet_template, name="sheet_template"),
    path("tasks/<int:pk>/edit/", views.edit_again, name="edit_again"),
    path("tasks/<int:pk>/opt-out/", views.opt_out, name="opt_out"),
    path("tasks/<int:pk>/mftrp-form/", views.mftrp_form, name="mftrp_form"),
    path("tasks/current-pending/<int:pk>/", views.cp_check, name="cp_check"),
    path("documents/<int:pk>/", views.helpful_doc, name="helpful_doc"),
    path("history/", views.history, name="history"),
    path(
        "hub/count/", clicks.count, name="home_link_count"
    ),  # MW 2026-11-15, anonymous counts only
    path("hub/link-counts/", clicks.report, name="home_link_counts"),
    path("site-visit/rsvp/", sitevisit_views.rsvp, name="sitevisit_rsvp"),  # MW 2026-11-15
    path("site-visit/rsvps/", sitevisit_views.staff_list, name="sitevisit_rsvps"),
    # Names on the Site Visit photographs (MW 2026-12-14)
    path("site-visit/photos/names/save/", photo_views.save, name="photo_tag_save"),
    path("site-visit/photos/names/remove/", photo_views.remove, name="photo_tag_remove"),
    path("site-visit/photos/names/", photo_views.staff_list, name="photo_tags"),
    path("results/", views.center_results, name="center_results"),
    path("core-reports/", views.core_reports, name="core_reports"),
    path("core-reports/<int:pk>/", views.core_report, name="core_report"),
    path("profile/", views.profile, name="profile"),
    path("profile/documents/<int:pk>/", views.my_document, name="my_document"),
    path("files/<int:file_pk>/", views.download, name="download"),
    # publications and grants (self-entry)
    path("outcomes/", ov.home, name="outcomes"),
    path("funding/", fv.page, name="funding"),  # MW 2026-11-10
    path(
        "funding/resources/", fv.page, {"part": "resources"}, name="funding_resources"
    ),  # MW 2026-11-14
    path("funding/news/", fv.page, {"part": "news"}, name="funding_news"),  # MW 2026-11-14
    path("funding/suggest/", fv.suggest, name="funding_suggest"),
    path("funding/letter/<int:pk>/", fv.letter, name="funding_letter"),
    path("outcomes/presentations/new/", ov.presentation, name="presentation_new"),
    path("outcomes/presentations/<int:pk>/", ov.presentation, name="presentation_edit"),
    path("outcomes/nudge/<int:pk>/", ov.nudge, name="outcome_nudge"),
    path("outcomes/new/<slug:kind>/", ov.new, name="outcome_new"),
    path("outcomes/<slug:kind>/<int:pk>/", ov.update, name="outcome_update"),
    path("outcomes/<slug:kind>/<int:pk>/confirm/", ov.confirm, name="outcome_confirm"),
    path("outcomes/<slug:kind>/<int:pk>/people/", ov.people, name="outcome_people"),
    path("outcomes/plans/<slug:kind>/", ov.plans, name="outcome_plans"),
    path("outcomes/delegates/add/", ov.delegate_add, name="outcome_delegate_add"),
    path("outcomes/delegates/<int:pk>/end/", ov.delegate_end, name="outcome_delegate_end"),
]

# The Member Hub section pages (MW 2026-11-25).
urlpatterns += hub_pages.urlpatterns
