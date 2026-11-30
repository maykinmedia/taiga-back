from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.translation import gettext_lazy as _


class WorkItemKind(models.TextChoices):
    USER_STORY = "userstory", _("User story")
    TASK = "task", _("Task")
    ISSUE = "issue", _("Issue")


def _view_fk(to, verbose_name):
    """A foreign key on a column of the database view: no constraint and no
    reverse accessor, as the view is read-only and not a real table."""
    return models.ForeignKey(
        to,
        null=True,
        blank=True,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="+",
        verbose_name=verbose_name,
    )


class WorkItem(models.Model):
    """A read-only row of the `workitems_workitem` database view, which
    combines the user stories, tasks and issues of all projects so they can
    be listed together in the admin.

    The view is created in this app's migrations; any change to the
    columns below needs a migration that recreates the view."""

    id = models.CharField(_("id"), max_length=32, primary_key=True)
    kind = models.CharField(_("kind"), max_length=16, choices=WorkItemKind.choices)
    object_id = models.IntegerField(_("object id"))
    ref = models.BigIntegerField(_("ref"), null=True)
    subject = models.TextField(_("subject"))
    description = models.TextField(_("description"))
    project = _view_fk("projects.Project", _("project"))
    milestone = _view_fk("milestones.Milestone", _("milestone"))
    owner = _view_fk(settings.AUTH_USER_MODEL, _("owner"))
    assigned_to = _view_fk(settings.AUTH_USER_MODEL, _("assigned to"))
    status_name = models.CharField(_("status"), max_length=255, null=True)
    is_closed = models.BooleanField(_("is closed"))
    is_blocked = models.BooleanField(_("is blocked"))
    type_name = models.CharField(_("type"), max_length=255, null=True)
    type_color = models.CharField(_("type color"), max_length=20, null=True)
    severity_name = models.CharField(_("severity"), max_length=255, null=True)
    severity_color = models.CharField(_("severity color"), max_length=20, null=True)
    priority_name = models.CharField(_("priority"), max_length=255, null=True)
    priority_color = models.CharField(_("priority color"), max_length=20, null=True)
    tags = ArrayField(models.TextField(), null=True, verbose_name=_("tags"))
    due_date = models.DateField(_("due date"), null=True)
    created_date = models.DateTimeField(_("created date"))
    modified_date = models.DateTimeField(_("modified date"))

    class Meta:
        managed = False
        db_table = "workitems_workitem"
        verbose_name = _("work item")
        verbose_name_plural = _("work items")
        ordering = ["-modified_date"]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.ref} {self.subject}"
