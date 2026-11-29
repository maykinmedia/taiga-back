from datetime import timedelta
from unittest import mock

import pytest

from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from taiga.projects.history.models import HistoryEntry
from taiga.projects.management.commands.send_slack_unassigned import Command
from tests import factories as f

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def slack_settings(settings):
    settings.SLACK_BOT_TOKEN = "token"
    settings.SLACK_CHANNEL = "#channel"
    settings.TAIGA_SITES_DOMAIN = "taiga.example.com"


@pytest.fixture
def web_client():
    with mock.patch(
        "taiga.projects.management.commands.send_slack_unassigned.WebClient"
    ) as m:
        yield m.return_value


def test_unassigned_issues_are_assigned_to_support_user(web_client):
    support_user = f.UserFactory(username="maykin-support")
    issue = f.IssueFactory(assigned_to=None)

    call_command(Command(), blacklist=None)

    issue.refresh_from_db()
    assert issue.assigned_to == support_user
    assert HistoryEntry.objects.filter(key=f"issues.issue:{issue.id}").exists()
    web_client.chat_postMessage.assert_called_once()
    assert f"#{issue.ref}" in web_client.chat_postMessage.call_args.kwargs["text"]


def test_issues_stay_unassigned_without_support_user(web_client):
    issue = f.IssueFactory(assigned_to=None)

    call_command(Command(), blacklist=None)

    issue.refresh_from_db()
    assert issue.assigned_to is None
    web_client.chat_postMessage.assert_called_once()


def test_assigned_and_old_issues_are_not_reassigned(web_client):
    f.UserFactory(username="maykin-support")
    other = f.UserFactory(username="other")
    assigned = f.IssueFactory(assigned_to=other)
    old = f.IssueFactory(assigned_to=None)
    old.created_date = timezone.now() - timedelta(hours=2)
    old.save()

    call_command(Command(), blacklist=None)

    assigned.refresh_from_db()
    old.refresh_from_db()
    assert assigned.assigned_to == other
    assert old.assigned_to is None
    web_client.chat_postMessage.assert_not_called()


def test_watchers_are_notified_of_assignment(web_client, settings):
    settings.CHANGE_NOTIFICATIONS_MIN_INTERVAL = 0
    support_user = f.UserFactory(username="maykin-support")
    watcher = f.UserFactory(username="watcher")
    issue = f.IssueFactory(assigned_to=None)
    f.MembershipFactory(project=issue.project, user=watcher, is_admin=True)
    issue.add_watcher(watcher)

    call_command(Command(), blacklist=None)

    recipients = [to for message in mail.outbox for to in message.to]
    assert watcher.email in recipients
    assert support_user.email not in recipients


def test_blacklisted_projects_are_skipped(web_client):
    f.UserFactory(username="maykin-support")
    by_slug = f.IssueFactory(assigned_to=None)
    by_id = f.IssueFactory(assigned_to=None)

    call_command(Command(), blacklist=[by_slug.project.slug, str(by_id.project.id)])

    by_slug.refresh_from_db()
    by_id.refresh_from_db()
    assert by_slug.assigned_to is None
    assert by_id.assigned_to is None
    web_client.chat_postMessage.assert_not_called()
