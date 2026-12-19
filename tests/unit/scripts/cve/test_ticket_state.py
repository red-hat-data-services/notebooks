"""Unit tests for scripts.cve.ticket_state (RHAI-153768)."""

from __future__ import annotations

import pytest

from scripts.cve.jira_client import JiraClient
from scripts.cve.ticket_state import (
    BUCKET_NOT_AUTO_FIXABLE,
    BUCKET_PR_OPENED,
    BUCKET_WAITING_AIPCC,
    BUCKET_WAITING_RPM,
    BUCKET_WAITING_UPSTREAM,
    FLAGGED_FIELD,
    IMPEDIMENT_VALUE,
    apply_ticket_state,
    build_state_fields,
    infer_bucket,
    merge_bucket_labels,
    should_flag,
)


def test_infer_bucket_committed() -> None:
    assert infer_bucket("committed") == BUCKET_PR_OPENED


def test_infer_bucket_not_fixable() -> None:
    assert infer_bucket("not_fixable") == BUCKET_NOT_AUTO_FIXABLE


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        ("package missing from AIPCC frozen index", BUCKET_WAITING_AIPCC),
        ("waiting on fondue MR", BUCKET_WAITING_AIPCC),
        ("needs weekly RPM lock renewal", BUCKET_WAITING_RPM),
        ("no fixed upstream version yet", BUCKET_WAITING_UPSTREAM),
        (None, BUCKET_WAITING_AIPCC),
    ],
)
def test_infer_bucket_blocked(reason: str | None, expected: str) -> None:
    assert infer_bucket("blocked", reason) == expected


@pytest.mark.parametrize("verdict", ["already_fixed", "not_a_bug", "no_changes", "needs_info"])
def test_infer_bucket_clear_state(verdict: str) -> None:
    assert infer_bucket(verdict) is None


def test_infer_bucket_unknown_raises() -> None:
    with pytest.raises(ValueError, match="cannot infer"):
        infer_bucket("mystery")


def test_merge_bucket_labels_replaces_previous() -> None:
    existing = ["SecurityTracking", "waiting-for-aipcc", "CVE-2026-1"]
    assert merge_bucket_labels(existing, BUCKET_PR_OPENED) == [
        "SecurityTracking",
        "CVE-2026-1",
        "pr-opened",
    ]


def test_merge_bucket_labels_clear() -> None:
    existing = ["SecurityTracking", "pr-opened"]
    assert merge_bucket_labels(existing, None) == ["SecurityTracking"]


def test_merge_bucket_labels_rejects_unknown() -> None:
    with pytest.raises(ValueError, match="unknown bucket"):
        merge_bucket_labels([], "not-a-real-bucket")


def test_should_flag_waiting_vs_pr() -> None:
    assert should_flag(BUCKET_WAITING_AIPCC) is True
    assert should_flag(BUCKET_PR_OPENED) is False
    assert should_flag(None) is False
    assert should_flag(BUCKET_PR_OPENED, flagged=True) is True


def test_build_state_fields_waiting() -> None:
    fields = build_state_fields(["SecurityTracking"], BUCKET_WAITING_RPM)
    assert fields["labels"] == ["SecurityTracking", "waiting-for-rpm"]
    assert fields[FLAGGED_FIELD] == IMPEDIMENT_VALUE


def test_build_state_fields_pr_opened_clears_flag() -> None:
    fields = build_state_fields(["SecurityTracking", "waiting-for-aipcc"], BUCKET_PR_OPENED)
    assert fields["labels"] == ["SecurityTracking", "pr-opened"]
    assert fields[FLAGGED_FIELD] is None


def test_apply_ticket_state_dry_run() -> None:
    client = JiraClient("https://jira.example", {})
    updates: list[dict] = []

    def fake_get(issue_key: str, fields: str) -> dict:
        return {"key": issue_key, "fields": {"labels": ["SecurityTracking", "waiting-for-rpm"]}}

    def fake_update(issue_key: str, fields: dict) -> None:
        updates.append({"key": issue_key, "fields": fields})

    client.get_issue = fake_get
    client.update_issue = fake_update

    result = apply_ticket_state(
        client,
        "RHAI-1",
        verdict="committed",
        dry_run=True,
    )
    assert result["dry_run"] is True
    assert result["fields"]["labels"] == ["SecurityTracking", "pr-opened"]
    assert result["fields"][FLAGGED_FIELD] is None
    assert updates == []


def test_apply_ticket_state_writes() -> None:
    client = JiraClient("https://jira.example", {})
    updates: list[dict] = []

    def fake_get(issue_key: str, fields: str) -> dict:
        return {"key": issue_key, "fields": {"labels": ["SecurityTracking"]}}

    def fake_update(issue_key: str, fields: dict) -> None:
        updates.append({"key": issue_key, "fields": fields})

    client.get_issue = fake_get
    client.update_issue = fake_update

    apply_ticket_state(client, "RHAI-2", bucket=BUCKET_WAITING_UPSTREAM)
    assert updates == [
        {
            "key": "RHAI-2",
            "fields": {
                "labels": ["SecurityTracking", "waiting-for-upstream"],
                FLAGGED_FIELD: IMPEDIMENT_VALUE,
            },
        }
    ]


def test_apply_ticket_state_clear() -> None:
    client = JiraClient("https://jira.example", {})
    updates: list[dict] = []

    def fake_get(issue_key: str, fields: str) -> dict:
        return {
            "key": issue_key,
            "fields": {"labels": ["SecurityTracking", "waiting-for-aipcc"]},
        }

    def fake_update(issue_key: str, fields: dict) -> None:
        updates.append({"key": issue_key, "fields": fields})

    client.get_issue = fake_get
    client.update_issue = fake_update

    apply_ticket_state(client, "RHAI-3", clear=True)
    assert updates[0]["fields"]["labels"] == ["SecurityTracking"]
    assert updates[0]["fields"][FLAGGED_FIELD] is None


def test_apply_ticket_state_needs_info_flags() -> None:
    client = JiraClient("https://jira.example", {})
    updates: list[dict] = []

    def fake_get(issue_key: str, fields: str) -> dict:
        return {"key": issue_key, "fields": {"labels": ["SecurityTracking"]}}

    def fake_update(issue_key: str, fields: dict) -> None:
        updates.append({"key": issue_key, "fields": fields})

    client.get_issue = fake_get
    client.update_issue = fake_update

    apply_ticket_state(client, "RHAI-4", verdict="needs_info")
    assert updates[0]["fields"]["labels"] == ["SecurityTracking"]
    assert updates[0]["fields"][FLAGGED_FIELD] == IMPEDIMENT_VALUE
