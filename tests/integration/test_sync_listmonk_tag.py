import json

import pytest
import responses

from django.core.management import call_command
from django.core.management.base import CommandError

from tests import factories as f

pytestmark = pytest.mark.django_db

LISTMONK_URL = "https://listmonk.example.com"
SUBSCRIBERS_URL = f"{LISTMONK_URL}/api/subscribers"


@pytest.fixture(autouse=True)
def listmonk_settings(settings):
    settings.LISTMONK_URL = LISTMONK_URL
    settings.LISTMONK_USER = "user"
    settings.LISTMONK_TOKEN = "token"


def subscribers_response(*emails, ids=None):
    return {"data": {"results": [
        {"id": (ids or {}).get(email, i + 1), "email": email} for i, email in enumerate(emails)
    ]}}


def project_member(email, tags=("openzaak",)):
    user = f.UserFactory(email=email)
    f.MembershipFactory(user=user, project=f.ProjectFactory(tags=list(tags)))
    return user


@pytest.mark.parametrize("missing", ["LISTMONK_URL", "LISTMONK_USER", "LISTMONK_TOKEN"])
def test_missing_settings_raise_error(settings, missing):
    setattr(settings, missing, "")

    with pytest.raises(CommandError):
        call_command("sync_listmonk_tag", tag="openzaak", list_id=5)


def test_tag_without_list_id_raises_error():
    with pytest.raises(CommandError):
        call_command("sync_listmonk_tag", tag="openzaak")


@responses.activate
def test_dry_run_makes_no_changes():
    project_member("new@example.com")
    responses.add(responses.GET, SUBSCRIBERS_URL, json=subscribers_response())

    call_command("sync_listmonk_tag", tag="openzaak", list_id=5)

    assert [call.request.method for call in responses.calls] == ["GET"]


@responses.activate
def test_apply_creates_new_subscriber():
    project_member("new@example.com")
    responses.add(responses.GET, SUBSCRIBERS_URL, json=subscribers_response())
    responses.add(responses.GET, SUBSCRIBERS_URL, json=subscribers_response())
    responses.add(responses.POST, SUBSCRIBERS_URL, json={})

    call_command("sync_listmonk_tag", tag="openzaak", list_id=5, apply=True)

    post = responses.calls[-1].request
    assert post.method == "POST"
    payload = json.loads(post.body)
    assert payload["email"] == "new@example.com"
    assert payload["lists"] == [5]


@responses.activate
def test_apply_adds_existing_subscriber_to_list():
    project_member("known@example.com")
    responses.add(responses.GET, SUBSCRIBERS_URL, json=subscribers_response())
    responses.add(responses.GET, SUBSCRIBERS_URL,
                  json=subscribers_response("known@example.com", ids={"known@example.com": 42}))
    responses.add(responses.PUT, f"{SUBSCRIBERS_URL}/lists", json={})

    call_command("sync_listmonk_tag", tag="openzaak", list_id=5, apply=True)

    put = responses.calls[-1].request
    assert put.method == "PUT"
    payload = json.loads(put.body)
    assert payload["ids"] == [42]
    assert payload["target_list_ids"] == [5]


@responses.activate
def test_existing_list_members_excluded_domains_and_other_tags_are_skipped():
    project_member("Already@Example.com")
    project_member("colleague@maykinmedia.nl")
    project_member("other@example.com", tags=["openformulieren"])
    responses.add(responses.GET, SUBSCRIBERS_URL, json=subscribers_response("already@example.com"))

    call_command("sync_listmonk_tag", tag="openzaak", list_id=5,
                 exclude_domain="maykinmedia.nl", apply=True)

    assert [call.request.method for call in responses.calls] == ["GET"]


@responses.activate
def test_default_mapping_syncs_every_list():
    responses.add(responses.GET, SUBSCRIBERS_URL, json=subscribers_response())

    call_command("sync_listmonk_tag")

    list_ids = sorted(
        int(call.request.params["list_id"]) for call in responses.calls
    )
    assert list_ids == [3, 4, 5, 5, 6, 7, 11, 14, 15, 16, 16]
