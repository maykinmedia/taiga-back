from datetime import timedelta
from unittest import mock

import pytest

from django.core.management import call_command
from django.utils import timezone

from taiga.projects.management.commands.send_slack_notifications import Command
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
        "taiga.projects.management.commands.send_slack_notifications.WebClient"
    ) as m:
        yield m.return_value


def make_issue(severity="Normal", priority="Normal", **kwargs):
    return f.IssueFactory(
        severity=f.SeverityFactory(name=severity),
        priority=f.PriorityFactory(name=priority),
        **kwargs,
    )


def test_critical_issue_is_sent_to_slack(web_client):
    issue = make_issue(severity="Critical")

    call_command(Command(), blacklist=None)

    web_client.chat_postMessage.assert_called_once()
    kwargs = web_client.chat_postMessage.call_args.kwargs
    assert kwargs["channel"] == "#channel"
    assert f"#{issue.ref}: {issue.subject}" in kwargs["text"]
    assert f"https://taiga.example.com/project/{issue.project.slug}/issue/{issue.ref}" in kwargs["text"]


def test_high_priority_issue_is_sent_to_slack(web_client):
    issue = make_issue(priority="High")

    cmd = Command()
    call_command(cmd, blacklist=None)

    assert list(cmd.issues) == [issue]
    web_client.chat_postMessage.assert_called_once()


def test_normal_issue_is_not_sent_to_slack(web_client):
    make_issue()

    call_command(Command(), blacklist=None)

    web_client.chat_postMessage.assert_not_called()


def test_lower_threshold_includes_higher_severities(web_client):
    important = make_issue(severity="Important")
    critical = make_issue(severity="Critical")
    make_issue(severity="Minor", priority="Low")

    cmd = Command()
    call_command(cmd, severity="important", blacklist=None)

    assert set(cmd.issues) == {important, critical}
    assert "or higher" in web_client.chat_postMessage.call_args.kwargs["text"]


def test_old_and_closed_issues_are_not_sent(web_client):
    old = make_issue(severity="Critical")
    old.created_date = timezone.now() - timedelta(minutes=10)
    old.save()
    make_issue(severity="Critical", status=f.IssueStatusFactory(is_closed=True))

    call_command(Command(), blacklist=None)

    web_client.chat_postMessage.assert_not_called()


def test_blacklisted_projects_are_skipped(web_client):
    by_slug = make_issue(severity="Critical")
    by_id = make_issue(severity="Critical")

    call_command(Command(), blacklist=[by_slug.project.slug, str(by_id.project.id)])

    web_client.chat_postMessage.assert_not_called()
