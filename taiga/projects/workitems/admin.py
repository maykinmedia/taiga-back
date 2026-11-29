from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from taiga.projects.admin_utils import (
    ClosedOpenListFilter,
    ProjectTagsArrayFieldListFilter,
    SHTFListFilter,
    SuperuserListFilter,
    SupportListFilter,
    TagsArrayFieldListFilter,
    custom_titled_filter,
    get_front_ref_link,
    get_front_subject_link,
    render_label,
)

from .models import WorkItem

ADMIN_CHANGE_URL_NAMES = {
    "userstory": "admin:userstories_userstory_change",
    "task": "admin:tasks_task_change",
    "issue": "admin:issues_issue_change",
}


class WorkItemClosedOpenListFilter(ClosedOpenListFilter):
    lookup_field = "is_closed"


class WorkItemSHTFListFilter(SHTFListFilter):
    # Only issues have a severity and priority, so this only matches issues.
    severity_lookup = "severity_name"
    priority_lookup = "priority_name"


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
        "get_type",
        "get_severity",
        "get_priority",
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
        WorkItemSHTFListFilter,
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

    class Media:
        css = {"all": ["issues/admin/labels.css"]}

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

    def get_label(self, field_name, obj):
        name = getattr(obj, f"{field_name}_name")
        if name is None:
            return self.get_empty_value_display()
        return render_label(
            f"{field_name}_name", name, getattr(obj, f"{field_name}_color")
        )

    @admin.display(description=_("Type"), ordering="type_name")
    def get_type(self, obj):
        return self.get_label("type", obj)

    @admin.display(description=_("Severity"), ordering="severity_name")
    def get_severity(self, obj):
        return self.get_label("severity", obj)

    @admin.display(description=_("Priority"), ordering="priority_name")
    def get_priority(self, obj):
        return self.get_label("priority", obj)

    @admin.display(description=_("Admin"))
    def get_admin_link(self, obj):
        url = reverse(ADMIN_CHANGE_URL_NAMES[obj.kind], args=[obj.object_id])
        return format_html("<a href='{}'>{}</a>", url, _("Edit"))
