from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from taiga.projects.admin_utils import (
    ClosedOpenListFilter,
    ProjectTagsArrayFieldListFilter,
    SuperuserListFilter,
    SupportListFilter,
    TagsArrayFieldListFilter,
    custom_titled_filter,
    get_front_ref_link,
    get_front_subject_link,
)

from .models import WorkItem

ADMIN_CHANGE_URL_NAMES = {
    "userstory": "admin:userstories_userstory_change",
    "task": "admin:tasks_task_change",
    "issue": "admin:issues_issue_change",
}


class WorkItemClosedOpenListFilter(ClosedOpenListFilter):
    lookup_field = "is_closed"


@admin.register(WorkItem)
class WorkItemAdmin(admin.ModelAdmin):
    """Read-only list of the user stories, tasks and issues of all projects
    together. Each row links to the item in the front-end and to its own
    admin page, where it can be edited."""

    list_display = [
        "get_ref",
        "get_subject",
        "kind",
        "project",
        "status_name",
        "assigned_to",
        "milestone",
        "type_name",
        "severity_name",
        "priority_name",
        "modified_date",
        "created_date",
        "due_date",
        "owner",
        "get_admin_link",
    ]
    list_display_links = None
    list_filter = [
        "kind",
        WorkItemClosedOpenListFilter,
        ProjectTagsArrayFieldListFilter,
        SuperuserListFilter,
        SupportListFilter,
        ("status_name", custom_titled_filter("Status")),
        ("type_name", custom_titled_filter("Type")),
        ("severity_name", custom_titled_filter("Severity")),
        ("priority_name", custom_titled_filter("Priority")),
        "is_blocked",
        "project",
        TagsArrayFieldListFilter,
    ]
    list_select_related = ["project", "milestone", "owner", "assigned_to"]
    search_fields = ["subject", "description", "ref", "project__name"]
    date_hierarchy = "created_date"
    ordering = ["-modified_date"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description=_("Ref"), ordering="ref")
    def get_ref(self, obj):
        return get_front_ref_link(obj, obj.kind)

    @admin.display(description=_("Subject"), ordering="subject")
    def get_subject(self, obj):
        return get_front_subject_link(obj, obj.kind)

    @admin.display(description=_("Admin"))
    def get_admin_link(self, obj):
        url = reverse(ADMIN_CHANGE_URL_NAMES[obj.kind], args=[obj.object_id])
        return format_html("<a href='{}'>{}</a>", url, _("Edit"))
