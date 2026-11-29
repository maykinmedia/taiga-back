import pytest

from django.core.management import call_command

from taiga.projects.models import Membership
from tests import factories as f

pytestmark = pytest.mark.django_db


def test_maykin_users_become_superuser_and_admin_member_of_all_projects():
    user = f.UserFactory(email="employee@maykinmedia.nl")
    project = f.ProjectFactory()
    role = f.RoleFactory(project=project)

    call_command("assign_superuser_to_all")

    user.refresh_from_db()
    assert user.is_superuser
    assert user.is_staff
    membership = Membership.objects.get(user=user, project=project)
    assert membership.is_admin
    assert membership.role == role


def test_other_users_are_left_alone():
    user = f.UserFactory(email="someone@example.com")
    project = f.ProjectFactory()
    f.RoleFactory(project=project)

    call_command("assign_superuser_to_all")

    user.refresh_from_db()
    assert not user.is_superuser
    assert not Membership.objects.filter(user=user, project=project).exists()


def test_inactive_maykin_users_are_left_alone():
    user = f.UserFactory(email="former@maykinmedia.nl", is_active=False)
    project = f.ProjectFactory()
    f.RoleFactory(project=project)

    call_command("assign_superuser_to_all")

    user.refresh_from_db()
    assert not user.is_superuser
    assert not Membership.objects.filter(user=user, project=project).exists()


def test_blocked_projects_are_skipped():
    user = f.UserFactory(email="employee@maykinmedia.nl")
    project = f.ProjectFactory(blocked_code="blocked-by-staff")
    f.RoleFactory(project=project)

    call_command("assign_superuser_to_all")

    assert not Membership.objects.filter(user=user, project=project).exists()


def test_existing_memberships_are_not_duplicated():
    user = f.UserFactory(email="employee@maykinmedia.nl")
    membership = f.MembershipFactory(user=user, is_admin=False)

    call_command("assign_superuser_to_all")

    memberships = Membership.objects.filter(user=user, project=membership.project)
    assert list(memberships) == [membership]
    assert not memberships.get().is_admin
