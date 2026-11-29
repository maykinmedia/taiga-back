
import datetime
from functools import reduce
from typing import List, NoReturn, Optional, Union, Any

from slack_sdk import WebClient
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import (BaseCommand, CommandError,
                                         CommandParser)
from django.db.models import Q, QuerySet
from django.utils import timezone

from taiga.projects.history.services import take_snapshot
from taiga.projects.issues.models import Issue
from taiga.projects.notifications.services import (analize_object_for_watchers,
                                                   send_notifications)

SUPPORT_USERNAME = "maykin-support"


class Command(BaseCommand):
    help = "Sends Slack notifications for recently-added issues that weren't assigned"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--last-updated",
            type=int,
            default=60,
            help="Send notifications for the issues created in the last x minutes. Default: 60."
        )
        parser.add_argument(
            "--blacklist",
            nargs="*",
            default=getattr(settings, "PROJECTS_NOTIFICATION_BLACKLIST", None),
            help="ids or slugs of the project(s) which shouldn't be taken into account when retrieving issues."
        )

    def send_message(self, message: str, channel: str):
        self.client.chat_postMessage(channel=settings.SLACK_CHANNEL,
                                     link_names=1,
                                     text=message)

    def get_issues(self, last_updated: int, blacklist: Optional[List[Union[str, int]]]) -> QuerySet:
        now = timezone.now()
        time_diff = now - datetime.timedelta(seconds=last_updated * 60)

        issues = Issue.objects.filter(
            created_date__gte=time_diff,
            assigned_to__isnull=True,
            status__is_closed=False
        )

        if blacklist:
            # The blacklist can mix ids and slugs; only numeric values can be matched on id
            ids = [int(value) for value in blacklist if str(value).isdigit()]
            issues = issues.exclude(Q(project__id__in=ids) | Q(project__slug__in=blacklist))

        return issues

    def assign_to_support_user(self, issues: List[Issue]) -> None:
        User = get_user_model()
        support_user = User.objects.filter(username=SUPPORT_USERNAME).first()
        if support_user is None:
            self.stdout.write(f"User '{SUPPORT_USERNAME}' not found, issues were not auto-assigned.")
            return

        for issue in issues:
            issue.assigned_to = support_user
            issue.save()
            # Same flow as the API: update watchers, record history, notify watchers
            analize_object_for_watchers(issue, "", support_user)
            history = take_snapshot(issue, user=support_user)
            if history:
                send_notifications(issue, history=history)

        self.stdout.write(f"Assigned {len(issues)} issue(s) to '{SUPPORT_USERNAME}'.")

    def handle(self, *args: Any, **options: Any) -> str:
        self.client = WebClient(token=settings.SLACK_BOT_TOKEN)

        issues = self.get_issues(options["last_updated"], options["blacklist"])
        self.issues = issues

        if issues.exists():
            domain = settings.TAIGA_SITES_DOMAIN
            issues_str = "\n".join(f"#{issue.ref}: {issue.subject} ({issue.project.slug}) - https://{domain}/project/{issue.project.slug}/issue/{issue.ref}" for issue in issues)

            # Should use Django pluralization instead, but messages should be sent in English
            message = (
                f"Taiga info: the following issue{'s were' if issues.count() > 1 else ' was'} recently added but not assigned:\n"
            )
            message += issues_str
            self.stdout.write(f"The following issues were found:\n{issues_str}")

            self.send_message(message, settings.SLACK_CHANNEL)
            style = self.style.SUCCESS
            self.stdout.write(
                style(f"Message sent")
            )

            # Evaluate the queryset first: after assigning, the issues no longer match the filter
            self.assign_to_support_user(list(issues))
        else:
            self.stdout.write("No corresponding issues found.")

        return "End of command."
