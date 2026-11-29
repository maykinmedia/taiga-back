from datetime import timedelta

import pytest

from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from tests import factories as f

pytestmark = pytest.mark.django_db


@pytest.fixture
def subscriber():
    return f.UserFactory(is_superuser=True, bio="Please notify issues to me")


def test_daily_update_is_sent_to_subscribed_superusers(subscriber):
    f.UserFactory(is_superuser=True, bio="")
    f.UserFactory(is_superuser=False, bio="notify issues")
    f.UserFactory(is_superuser=True, is_active=False, bio="notify issues")
    issue = f.IssueFactory()

    call_command("send_daily_issue_update")

    assert [message.to for message in mail.outbox] == [[subscriber.email]]
    body = mail.outbox[0].body
    assert issue.project.slug in body


def test_daily_update_lists_only_recent_open_issues(subscriber):
    recent = f.IssueFactory()
    closed = f.IssueFactory(status=f.IssueStatusFactory(is_closed=True))
    old = f.IssueFactory()
    # Issue.save() always bumps modified_date, so bypass it
    old.__class__.objects.filter(pk=old.pk).update(modified_date=timezone.now() - timedelta(days=2))

    call_command("send_daily_issue_update")

    body = mail.outbox[0].body
    assert recent.project.slug in body
    assert closed.project.slug not in body
    assert old.project.slug not in body


def test_monthly_update_is_sent_to_subscribed_superusers(subscriber):
    f.UserFactory(is_superuser=True, bio="")
    issue = f.IssueFactory(type=f.IssueTypeFactory(name="Bug"))

    call_command("send_monthly_issue_update")

    assert [message.to for message in mail.outbox] == [[subscriber.email]]
    body = mail.outbox[0].body
    assert issue.project.slug in body


def test_monthly_update_skips_closed_issues_and_blocked_projects(subscriber):
    open_issue = f.IssueFactory()
    closed = f.IssueFactory(status=f.IssueStatusFactory(is_closed=True))
    blocked = f.IssueFactory(project=f.ProjectFactory(blocked_code="blocked-by-staff"))

    call_command("send_monthly_issue_update")

    body = mail.outbox[0].body
    assert open_issue.project.slug in body
    assert closed.project.slug not in body
    assert blocked.project.slug not in body


def test_no_email_without_subscribers():
    f.IssueFactory()

    call_command("send_daily_issue_update")
    call_command("send_monthly_issue_update")

    assert mail.outbox == []
