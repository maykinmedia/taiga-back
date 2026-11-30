# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos Ventures SL

"""Admin list filters and helpers shared by the projects, issues, tasks and
userstories admin, so the "global overview across projects" admin
pages stay consistent without triplicating the same filter code."""

import re
from functools import reduce
from operator import or_

from django.conf import settings
from django.contrib import admin
from django.db.models import Q
from django.utils.html import format_html
from django.utils.http import urlencode

from taiga.base.utils.urls import get_absolute_url
from taiga.front.urls import urls as front_urls
from taiga.projects.models import Project
from taiga.users.models import User


class SuperuserListFilter(admin.SimpleListFilter):
    title = "Assigned to Maykiner"
    parameter_name = "maykiners"

    def lookups(self, request, model_admin):
        qs = User.objects.filter(email__icontains='maykinmedia.nl', is_active=True).order_by('full_name')
        return [('None', 'None'), ('Me', 'Me')] + [(u.id, u.full_name) for u in qs]

    def queryset(self, request, queryset):
        if self.value():
            if self.value() == 'None':
                return queryset.filter(assigned_to__isnull=True)
            elif self.value() == 'Me':
                return queryset.filter(assigned_to=request.user)
            else:
                return queryset.filter(assigned_to__id=self.value())


class SupportListFilter(admin.SimpleListFilter):
    """Filters on items assigned to the support members configured in
    `settings.SUPPORT_USERNAMES`, either all of them or a single one."""
    title = "Assigned to support"
    parameter_name = "support"

    def get_support_users(self):
        return User.objects.filter(
            username__in=settings.SUPPORT_USERNAMES, is_active=True
        ).order_by("full_name")

    def lookups(self, request, model_admin):
        return [("all", "All support members")] + [
            (str(u.id), u.full_name) for u in self.get_support_users()
        ]

    def queryset(self, request, queryset):
        if self.value() == "all":
            return queryset.filter(assigned_to__in=self.get_support_users())
        if self.value():
            return queryset.filter(assigned_to__in=self.get_support_users(),
                                   assigned_to__id=self.value())
        return queryset


class ClosedOpenListFilter(admin.SimpleListFilter):
    """Filters on an "is closed" boolean lookup. Issue and Task expose this
    via their `status`, while UserStory has its own `is_closed` field, so
    subclass and override `lookup_field` where the default doesn't apply."""
    title = "Closed or Open"
    parameter_name = "closed_open"
    lookup_field = "status__is_closed"

    def lookups(self, request, model_admin):
        return [
            ('open', 'Open'),
            ('closed', 'Closed')
        ]

    def queryset(self, request, queryset):
        if self.value():
            if self.value() == 'open':
                return queryset.filter(**{self.lookup_field: False})
            if self.value() == 'closed':
                return queryset.filter(**{self.lookup_field: True})


class TagsArrayFieldListFilter(admin.SimpleListFilter):
    """An admin list filter for the model's own `tags` ArrayField."""
    title = "Tags"
    parameter_name = "tags"

    def lookups(self, request, model_admin):
        """Return the filtered queryset."""
        queryset_values = model_admin.model.objects.values_list(
            self.parameter_name, flat=True
        )
        values = []
        for sublist in queryset_values:
            if sublist:
                for value in sublist:
                    if value:
                        values.append((value, value))
            else:
                values.append(("null", "-"))
        return sorted(set(values))

    def queryset(self, request, queryset):
        """Return the filtered queryset."""
        lookup_value = self.value()
        if lookup_value:
            if lookup_value == "null":
                # Tags default to an empty list, but can also be NULL
                queryset = queryset.filter(
                    Q(**{"{}__isnull".format(self.parameter_name): True})
                    | Q(**{self.parameter_name: []})
                )
            else:
                queryset = queryset.filter(
                    **{"{}__contains".format(self.parameter_name): [lookup_value]}
                )
        return queryset


class ProjectTagsArrayFieldListFilter(admin.SimpleListFilter):
    """An admin list filter for the parent project's `tags` ArrayField."""
    title = "Project tags"
    parameter_name = "project_tags"

    def lookups(self, request, model_admin):
        """Return the filtered queryset."""
        queryset_values = Project.objects.values_list(
            "tags", flat=True
        )
        values = []
        for sublist in queryset_values:
            if sublist:
                for value in sublist:
                    if value:
                        values.append((value, value))
            else:
                values.append(("null", "-"))
        return sorted(set(values))

    def queryset(self, request, queryset):
        """Return the filtered queryset."""
        lookup_value = self.value()
        if lookup_value:
            if lookup_value == "null":
                # Tags default to an empty list, but can also be NULL
                queryset = queryset.filter(
                    Q(project__tags__isnull=True) | Q(project__tags=[])
                )
            else:
                queryset = queryset.filter(project__tags__contains=[lookup_value])
        return queryset


# Borrowed priority/severity filters from Victorien's work in send_sms_notifications
SEVERITY_CHOICES = ["wishlist", "minor", "normal", "important", "critical"]
PRIORITY_CHOICES = ["low", "normal", "high"]


def get_filters(severity, priority, severity_lookup="severity__name",
                priority_lookup="priority__name"):
    """Return Q objects matching the given severity and priority or higher."""
    severity_filters = reduce(or_, [
        Q(**{"{}__icontains".format(severity_lookup): name})
        for name in SEVERITY_CHOICES[SEVERITY_CHOICES.index(severity):]
    ])
    priority_filters = reduce(or_, [
        Q(**{"{}__icontains".format(priority_lookup): name})
        for name in PRIORITY_CHOICES[PRIORITY_CHOICES.index(priority):]
    ])
    return (severity_filters, priority_filters)


class SHTFListFilter(admin.SimpleListFilter):
    """Filters on items with a high severity or priority. Subclass and
    override the lookups where the severity and priority names aren't on
    the `severity` and `priority` relations."""
    title = "SHTF"
    parameter_name = "shtf"
    severity_lookup = "severity__name"
    priority_lookup = "priority__name"

    def lookups(self, request, model_admin):
        return [
            ('light_shit', '>=Important|High'),
            ('heavy_shit', 'Critical+High')
        ]

    def queryset(self, request, queryset):
        thresholds = {
            "light_shit": ("important", "high"),
            "heavy_shit": ("critical", "high"),
        }
        if self.value() in thresholds:
            severity_filters, priority_filters = get_filters(
                *thresholds[self.value()],
                severity_lookup=self.severity_lookup,
                priority_lookup=self.priority_lookup,
            )
            return queryset.filter(severity_filters | priority_filters)


HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}){1,2}$")
DEFAULT_LABEL_COLOR = "#999999"


def get_label_color(color):
    """Only allow hex colours in the inline style, as the colour of a
    type/severity/priority is set by project admins."""
    return color if color and HEX_COLOR_RE.match(color) else DEFAULT_LABEL_COLOR


def render_label(filter_lookup, name, color):
    """A coloured label (see issues/admin/labels.css) linking to the list
    view filtered on `filter_lookup=name`."""
    return format_html(
        "<a href='?{}' class='issue-label' style='--label-color: {};'>{}</a>",
        urlencode({filter_lookup: name}),
        get_label_color(color),
        name,
    )


def custom_titled_filter(title):
    class Wrapper(admin.FieldListFilter):
        def __new__(cls, *args, **kwargs):
            instance = admin.FieldListFilter.create(*args, **kwargs)
            instance.title = title
            return instance
    return Wrapper


def get_front_ref_link(obj, front_url_type):
    """Clickable link to `obj`'s ref, pointing at its front-end detail page.
    `front_url_type` is a key into taiga.front.urls.urls (e.g. "issue",
    "task", "userstory") so each admin gets the right URL shape (userstories
    are served under /us/ rather than /userstory/)."""
    path = front_urls[front_url_type].format(obj.project.slug, obj.ref)
    return format_html("<a target='_blank' href='{}'>{}</a>", get_absolute_url(path), obj.ref)


def get_front_subject_link(obj, front_url_type):
    """Same as `get_front_ref_link`, but displaying the subject as link text."""
    path = front_urls[front_url_type].format(obj.project.slug, obj.ref)
    return format_html("<a target='_blank' href='{}'>{}</a>", get_absolute_url(path), obj.subject)
