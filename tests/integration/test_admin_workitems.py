import pytest
from django.urls import reverse

from taiga.projects.userstories.models import UserStory
from taiga.projects.workitems.models import WorkItem
from tests import factories as f

pytestmark = pytest.mark.django_db

CHANGELIST_URL = reverse("admin:workitems_workitem_changelist")


@pytest.fixture
def superuser():
    return f.UserFactory(username="admin", is_superuser=True, is_staff=True)


@pytest.fixture
def admin_client(client, superuser):
    client.login(superuser)
    return client


@pytest.fixture
def items():
    user_story = f.UserStoryFactory(subject="Story about logging in")
    return {
        "userstory": user_story,
        "task": f.TaskFactory(user_story=user_story, subject="Build the login form"),
        "issue": f.IssueFactory(subject="Login button is broken"),
    }


def get_changelist_items(client, **params):
    response = client.get(CHANGELIST_URL, params)
    assert response.status_code == 200
    return {(item.kind, item.object_id) for item in response.context["cl"].queryset}


def test_view_contains_userstories_tasks_and_issues(items):
    assert {(item.kind, item.object_id) for item in WorkItem.objects.all()} == {
        ("userstory", items["userstory"].id),
        ("task", items["task"].id),
        ("issue", items["issue"].id),
    }


def test_view_copies_the_common_fields(items):
    task = items["task"]

    work_item = WorkItem.objects.get(id=f"task-{task.id}")

    assert work_item.ref == task.ref
    assert work_item.subject == task.subject
    assert work_item.project == task.project
    assert work_item.owner == task.owner
    assert work_item.milestone == task.milestone
    assert work_item.status_name == task.status.name
    assert work_item.tags == task.tags
    assert work_item.due_date == task.due_date


def test_view_only_has_type_severity_and_priority_for_issues(items):
    issue = items["issue"]

    issue_item = WorkItem.objects.get(id=f"issue-{issue.id}")
    task_item = WorkItem.objects.get(id="task-{}".format(items["task"].id))

    assert issue_item.type_name == issue.type.name
    assert issue_item.severity_name == issue.severity.name
    assert issue_item.priority_name == issue.priority.name
    assert task_item.type_name is None
    assert task_item.severity_name is None
    assert task_item.priority_name is None


def test_view_uses_the_closed_status_for_tasks_and_issues():
    task = f.TaskFactory(status=f.TaskStatusFactory(is_closed=True))
    issue = f.IssueFactory(status=f.IssueStatusFactory(is_closed=False))

    assert WorkItem.objects.get(id=f"task-{task.id}").is_closed is True
    assert WorkItem.objects.get(id=f"issue-{issue.id}").is_closed is False


def test_view_uses_the_own_closed_flag_for_userstories():
    user_story = f.UserStoryFactory(status=f.UserStoryStatusFactory(is_closed=False))
    UserStory.objects.filter(id=user_story.id).update(is_closed=True)

    assert WorkItem.objects.get(id=f"userstory-{user_story.id}").is_closed is True


def test_changelist_lists_all_kinds(admin_client, items):
    assert get_changelist_items(admin_client) == {
        ("userstory", items["userstory"].id),
        ("task", items["task"].id),
        ("issue", items["issue"].id),
    }


def test_changelist_requires_staff(client, items):
    client.login(f.UserFactory(is_staff=False))

    response = client.get(CHANGELIST_URL)

    assert response.status_code == 302


def test_kind_filter(admin_client, items):
    assert get_changelist_items(admin_client, kind="issue") == {
        ("issue", items["issue"].id)
    }


def test_closed_open_filter(admin_client):
    open_task = f.TaskFactory(status=f.TaskStatusFactory(is_closed=False))
    closed_issue = f.IssueFactory(status=f.IssueStatusFactory(is_closed=True))
    closed_user_story = open_task.user_story
    UserStory.objects.filter(id=closed_user_story.id).update(is_closed=True)

    assert get_changelist_items(admin_client, closed_open="closed") == {
        ("issue", closed_issue.id),
        ("userstory", closed_user_story.id),
    }
    assert get_changelist_items(admin_client, closed_open="open") == {
        ("task", open_task.id)
    }


def test_assigned_to_me_filter(admin_client, superuser, items):
    items["task"].assigned_to = superuser
    items["task"].save()

    assert get_changelist_items(admin_client, maykiners="Me") == {
        ("task", items["task"].id)
    }


def test_search_on_subject(admin_client, items):
    assert get_changelist_items(admin_client, q="broken") == {
        ("issue", items["issue"].id)
    }


def test_search_on_ref(admin_client, items):
    ref = items["issue"].ref

    result = get_changelist_items(admin_client, q=str(ref))

    assert ("issue", items["issue"].id) in result


def test_changelist_links_to_front_and_admin_page(admin_client, items):
    issue = items["issue"]

    response = admin_client.get(CHANGELIST_URL, {"kind": "issue"})

    content = response.content.decode()
    assert f"/project/{issue.project.slug}/issue/{issue.ref}" in content
    assert reverse("admin:issues_issue_change", args=[issue.id]) in content


def test_changelist_links_userstories_to_the_us_front_url(admin_client, items):
    user_story = items["userstory"]

    response = admin_client.get(CHANGELIST_URL, {"kind": "userstory"})

    content = response.content.decode()
    assert f"/project/{user_story.project.slug}/us/{user_story.ref}" in content
    assert (
        reverse("admin:userstories_userstory_change", args=[user_story.id]) in content
    )


def test_changelist_escapes_the_subject(admin_client):
    f.IssueFactory(subject="<script>alert(1)</script>")

    response = admin_client.get(CHANGELIST_URL)

    content = response.content.decode()
    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in content


def test_work_items_cannot_be_added(admin_client):
    response = admin_client.get(reverse("admin:workitems_workitem_add"))

    assert response.status_code == 403


def test_work_items_cannot_be_deleted(admin_client, items):
    work_item_id = "issue-{}".format(items["issue"].id)

    response = admin_client.post(
        reverse("admin:workitems_workitem_delete", args=[work_item_id]), {"post": "yes"}
    )

    assert response.status_code == 403
    assert WorkItem.objects.filter(id=work_item_id).exists()


def make_issue(severity="Normal", priority="Normal", type_name="Bug", color="#E44057"):
    issue = f.IssueFactory()
    issue.type.name = type_name
    issue.type.color = color
    issue.type.save()
    issue.severity.name = severity
    issue.severity.color = color
    issue.severity.save()
    issue.priority.name = priority
    issue.priority.color = color
    issue.priority.save()
    return issue


def test_view_copies_the_issue_label_colors():
    issue = make_issue(color="#E44057")

    work_item = WorkItem.objects.get(id=f"issue-{issue.id}")

    assert work_item.type_color == "#E44057"
    assert work_item.severity_color == "#E44057"
    assert work_item.priority_color == "#E44057"


def test_changelist_includes_label_stylesheet(admin_client):
    response = admin_client.get(CHANGELIST_URL)

    assert "issues/admin/labels.css" in response.rendered_content


def test_changelist_shows_coloured_labels_for_issues(admin_client):
    make_issue(severity="Critical", priority="High", type_name="Bug", color="#E44057")

    content = admin_client.get(CHANGELIST_URL).rendered_content

    assert (
        "<a href='?type_name=Bug' class='issue-label' style='--label-color: #E44057;'>Bug</a>"
        in content
    )
    assert "<a href='?severity_name=Critical' class='issue-label'" in content
    assert "<a href='?priority_name=High' class='issue-label'" in content


def test_label_links_filter_the_changelist(admin_client):
    issue = make_issue(severity="Critical")
    make_issue(severity="Minor")

    result = get_changelist_items(admin_client, severity_name="Critical")

    assert result == {("issue", issue.id)}


def test_labels_fall_back_to_grey_for_non_hex_colors(admin_client):
    make_issue(type_name="Bug", color="red;top:url(x)")

    content = admin_client.get(CHANGELIST_URL).rendered_content

    assert "style='--label-color: #999999;'>Bug</a>" in content
    assert "url(x)" not in content


def test_no_labels_for_userstories_and_tasks(admin_client):
    f.TaskFactory()

    content = admin_client.get(CHANGELIST_URL, {"kind": "task"}).rendered_content

    assert "class='issue-label'" not in content


def test_shtf_filter_light(admin_client):
    important = make_issue(severity="Important", priority="Normal")
    high = make_issue(severity="Normal", priority="High")
    make_issue(severity="Normal", priority="Normal")
    f.TaskFactory()

    result = get_changelist_items(admin_client, shtf="light_shit")

    assert result == {("issue", important.id), ("issue", high.id)}


def test_shtf_filter_heavy(admin_client):
    critical = make_issue(severity="Critical", priority="Low")
    high = make_issue(severity="Normal", priority="High")
    make_issue(severity="Important", priority="Normal")

    result = get_changelist_items(admin_client, shtf="heavy_shit")

    assert result == {("issue", critical.id), ("issue", high.id)}
