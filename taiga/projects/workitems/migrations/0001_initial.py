import django.contrib.postgres.fields
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

CREATE_VIEW_SQL = """
CREATE VIEW workitems_workitem AS
    SELECT
        'userstory-' || us.id AS id,
        'userstory' AS kind,
        us.id AS object_id,
        us.ref,
        us.subject,
        us.description,
        us.project_id,
        us.milestone_id,
        us.owner_id,
        us.assigned_to_id,
        status.name AS status_name,
        us.is_closed,
        us.is_blocked,
        NULL::varchar AS type_name,
        NULL::varchar AS type_color,
        NULL::varchar AS severity_name,
        NULL::varchar AS severity_color,
        NULL::varchar AS priority_name,
        NULL::varchar AS priority_color,
        us.tags,
        us.due_date,
        us.created_date,
        us.modified_date
    FROM userstories_userstory us
    LEFT JOIN projects_userstorystatus status ON status.id = us.status_id

    UNION ALL

    SELECT
        'task-' || task.id,
        'task',
        task.id,
        task.ref,
        task.subject,
        task.description,
        task.project_id,
        task.milestone_id,
        task.owner_id,
        task.assigned_to_id,
        status.name,
        COALESCE(status.is_closed, FALSE),
        task.is_blocked,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        task.tags,
        task.due_date,
        task.created_date,
        task.modified_date
    FROM tasks_task task
    LEFT JOIN projects_taskstatus status ON status.id = task.status_id

    UNION ALL

    SELECT
        'issue-' || issue.id,
        'issue',
        issue.id,
        issue.ref,
        issue.subject,
        issue.description,
        issue.project_id,
        issue.milestone_id,
        issue.owner_id,
        issue.assigned_to_id,
        status.name,
        COALESCE(status.is_closed, FALSE),
        issue.is_blocked,
        type.name,
        type.color,
        severity.name,
        severity.color,
        priority.name,
        priority.color,
        issue.tags,
        issue.due_date,
        issue.created_date,
        issue.modified_date
    FROM issues_issue issue
    LEFT JOIN projects_issuestatus status ON status.id = issue.status_id
    LEFT JOIN projects_issuetype type ON type.id = issue.type_id
    LEFT JOIN projects_severity severity ON severity.id = issue.severity_id
    LEFT JOIN projects_priority priority ON priority.id = issue.priority_id;
"""

DROP_VIEW_SQL = "DROP VIEW IF EXISTS workitems_workitem;"


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("projects", "0068_project_archived_code"),
        ("milestones", "0003_auto_20200615_0811"),
        ("userstories", "0021_auto_20201202_0850"),
        ("tasks", "0013_auto_20200615_0811"),
        ("issues", "0009_auto_20200615_0811"),
    ]

    operations = [
        migrations.RunSQL(CREATE_VIEW_SQL, DROP_VIEW_SQL),
        migrations.CreateModel(
            name="WorkItem",
            fields=[
                (
                    "id",
                    models.CharField(
                        max_length=32,
                        primary_key=True,
                        serialize=False,
                        verbose_name="id",
                    ),
                ),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("userstory", "User story"),
                            ("task", "Task"),
                            ("issue", "Issue"),
                        ],
                        max_length=16,
                        verbose_name="kind",
                    ),
                ),
                ("object_id", models.IntegerField(verbose_name="object id")),
                ("ref", models.BigIntegerField(null=True, verbose_name="ref")),
                ("subject", models.TextField(verbose_name="subject")),
                ("description", models.TextField(verbose_name="description")),
                (
                    "status_name",
                    models.CharField(max_length=255, null=True, verbose_name="status"),
                ),
                ("is_closed", models.BooleanField(verbose_name="is closed")),
                ("is_blocked", models.BooleanField(verbose_name="is blocked")),
                (
                    "type_name",
                    models.CharField(max_length=255, null=True, verbose_name="type"),
                ),
                (
                    "severity_name",
                    models.CharField(
                        max_length=255, null=True, verbose_name="severity"
                    ),
                ),
                (
                    "priority_name",
                    models.CharField(
                        max_length=255, null=True, verbose_name="priority"
                    ),
                ),
                (
                    "type_color",
                    models.CharField(
                        max_length=20, null=True, verbose_name="type color"
                    ),
                ),
                (
                    "severity_color",
                    models.CharField(
                        max_length=20, null=True, verbose_name="severity color"
                    ),
                ),
                (
                    "priority_color",
                    models.CharField(
                        max_length=20, null=True, verbose_name="priority color"
                    ),
                ),
                (
                    "tags",
                    django.contrib.postgres.fields.ArrayField(
                        base_field=models.TextField(),
                        null=True,
                        size=None,
                        verbose_name="tags",
                    ),
                ),
                ("due_date", models.DateField(null=True, verbose_name="due date")),
                ("created_date", models.DateTimeField(verbose_name="created date")),
                ("modified_date", models.DateTimeField(verbose_name="modified date")),
                (
                    "assigned_to",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="assigned to",
                    ),
                ),
                (
                    "milestone",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="milestones.milestone",
                        verbose_name="milestone",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="owner",
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="projects.project",
                        verbose_name="project",
                    ),
                ),
            ],
            options={
                "verbose_name": "work item",
                "verbose_name_plural": "work items",
                "db_table": "workitems_workitem",
                "ordering": ["-modified_date"],
                "managed": False,
            },
        ),
    ]
