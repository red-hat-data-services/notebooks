"""Record queryable triage/remediation state on ProdSec CVE tickets (RHAI-153768).

After ``/fix-cve`` finishes a ticket it must leave a **discrete bucket label**
and, when waiting, set Jira **Flagged / Impediment** (the Blocked field —
``customfield_10021``). Do **not** encode blocked via priority.

Bucket labels (mutually exclusive):

- ``pr-opened`` — fix PR exists
- ``waiting-for-aipcc`` — AIPCC / fondue / frozen index
- ``waiting-for-rpm`` — weekly RPM lock renewal
- ``waiting-for-upstream`` — no fixed upstream version yet
- ``not-auto-fixable`` — e.g. go/npm; needs a different path

Usage::

    python scripts/cve/ticket_state.py RHAI-50187 --bucket waiting-for-aipcc
    python scripts/cve/ticket_state.py RHAI-50187 --verdict committed
    python scripts/cve/ticket_state.py RHAI-50187 --verdict blocked --reason aipcc --dry-run
"""

from __future__ import annotations

import argparse
import sys

from scripts.cve.jira_client import JiraClient

# Jira "Flagged" / Impediment — the Blocked field (not priority, not a status).
FLAGGED_FIELD = "customfield_10021"
IMPEDIMENT_VALUE: list[dict[str, str]] = [{"value": "Impediment"}]

BUCKET_PR_OPENED = "pr-opened"
BUCKET_WAITING_AIPCC = "waiting-for-aipcc"
BUCKET_WAITING_RPM = "waiting-for-rpm"
BUCKET_WAITING_UPSTREAM = "waiting-for-upstream"
BUCKET_NOT_AUTO_FIXABLE = "not-auto-fixable"

BUCKET_LABELS: frozenset[str] = frozenset(
    {
        BUCKET_PR_OPENED,
        BUCKET_WAITING_AIPCC,
        BUCKET_WAITING_RPM,
        BUCKET_WAITING_UPSTREAM,
        BUCKET_NOT_AUTO_FIXABLE,
    }
)

# Waiting buckets set Flagged; pr-opened clears it.
WAITING_BUCKETS: frozenset[str] = frozenset(
    {
        BUCKET_WAITING_AIPCC,
        BUCKET_WAITING_RPM,
        BUCKET_WAITING_UPSTREAM,
        BUCKET_NOT_AUTO_FIXABLE,
    }
)

# Substrings in a free-text reason → waiting-for-aipcc / rpm / upstream.
_REASON_AIPCC = ("aipcc", "fondue", "index", "frozen")
_REASON_RPM = ("rpm",)
_REASON_UPSTREAM = ("upstream", "no fixed", "no fix", "unfixed")

ISSUE_FIELDS = f"key,labels,{FLAGGED_FIELD}"


def infer_bucket(verdict: str, reason: str | None = None) -> str | None:
    """Map a ``/fix-cve`` verdict (+ optional reason) to a bucket label.

    Returns ``None`` when the run should **clear** bucket labels (and Flagged)
    without setting a new one — e.g. ``already_fixed`` / ``not_a_bug``.
    """
    normalized = verdict.strip().lower()
    if normalized == "committed":
        return BUCKET_PR_OPENED
    if normalized == "not_fixable":
        return BUCKET_NOT_AUTO_FIXABLE
    if normalized == "blocked":
        return _bucket_from_reason(reason) or BUCKET_WAITING_AIPCC
    if normalized in {"already_fixed", "not_a_bug", "no_changes"}:
        return None
    if normalized in {"needs_info", "research"}:
        # Flagged via apply path when bucket is None but flagged=True — callers
        # should pass flagged explicitly; infer leaves bucket unset.
        return None
    if reason:
        inferred = _bucket_from_reason(reason)
        if inferred:
            return inferred
    raise ValueError(f"cannot infer bucket from verdict={verdict!r} reason={reason!r}")


def _bucket_from_reason(reason: str | None) -> str | None:
    if not reason:
        return None
    text = reason.lower()
    if any(token in text for token in _REASON_RPM):
        return BUCKET_WAITING_RPM
    if any(token in text for token in _REASON_UPSTREAM):
        return BUCKET_WAITING_UPSTREAM
    if any(token in text for token in _REASON_AIPCC):
        return BUCKET_WAITING_AIPCC
    return None


def should_flag(bucket: str | None, *, flagged: bool | None = None) -> bool:
    """Whether Flagged/Impediment should be set.

    Explicit ``flagged`` wins. Otherwise waiting buckets are flagged;
    ``pr-opened`` and clear-state (``None``) are not.
    """
    if flagged is not None:
        return flagged
    return bucket in WAITING_BUCKETS


def merge_bucket_labels(existing: list[str], bucket: str | None) -> list[str]:
    """Replace any prior bucket label with ``bucket`` (or remove all if None)."""
    kept = [label for label in existing if label not in BUCKET_LABELS]
    if bucket is not None:
        if bucket not in BUCKET_LABELS:
            raise ValueError(f"unknown bucket label: {bucket!r}")
        kept.append(bucket)
    # Stable unique order: preserve first-seen non-bucket labels, then bucket.
    seen: set[str] = set()
    result: list[str] = []
    for label in kept:
        if label not in seen:
            seen.add(label)
            result.append(label)
    return result


def build_state_fields(
    existing_labels: list[str],
    bucket: str | None,
    *,
    flagged: bool | None = None,
) -> dict:
    """Fields payload for ``JiraClient.update_issue``."""
    set_flag = should_flag(bucket, flagged=flagged)
    return {
        "labels": merge_bucket_labels(existing_labels, bucket),
        FLAGGED_FIELD: IMPEDIMENT_VALUE if set_flag else None,
    }


def apply_ticket_state(
    client: JiraClient,
    issue_key: str,
    *,
    bucket: str | None = None,
    verdict: str | None = None,
    reason: str | None = None,
    flagged: bool | None = None,
    clear: bool = False,
    dry_run: bool = False,
) -> dict:
    """Apply mutually exclusive bucket label + Flagged on one issue.

    Pass ``bucket`` explicitly, or ``verdict`` (+ optional ``reason``) to infer.
    Use ``clear=True`` (or a clear-state verdict) to remove bucket labels and
    clear Flagged. ``needs_info`` / ``research`` clear the bucket set Flagged.
    """
    if clear:
        bucket = None
        if flagged is None:
            flagged = False
    elif bucket is None:
        if verdict is None:
            raise ValueError("provide bucket=, verdict=, or clear=True")
        bucket = infer_bucket(verdict, reason)
        if flagged is None and verdict.strip().lower() in {"needs_info", "research"}:
            flagged = True

    if bucket is not None and bucket not in BUCKET_LABELS:
        raise ValueError(f"unknown bucket label: {bucket!r}")

    issue = client.get_issue(issue_key, ISSUE_FIELDS)
    existing = [str(label) for label in (issue.get("fields") or {}).get("labels") or []]
    fields = build_state_fields(existing, bucket, flagged=flagged)

    if dry_run:
        return {"issue_key": issue_key, "dry_run": True, "fields": fields}

    client.update_issue(issue_key, fields)
    return {"issue_key": issue_key, "dry_run": False, "fields": fields}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("issue_key", help="RHOAIENG / RHAI / RHAIENG issue key")
    parser.add_argument(
        "--bucket",
        choices=sorted(BUCKET_LABELS),
        help="Bucket label to apply (mutually exclusive set)",
    )
    parser.add_argument("--verdict", help="fix-cve verdict to infer bucket from")
    parser.add_argument("--reason", help="Free-text reason for blocked (aipcc/rpm/upstream)")
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Remove all bucket labels and clear Flagged",
    )
    parser.add_argument(
        "--flag",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Force Flagged on/off (default: derived from bucket)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print planned fields only")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    client = JiraClient.from_env()

    if args.clear:
        result = apply_ticket_state(
            client,
            args.issue_key,
            clear=True,
            dry_run=args.dry_run,
        )
    else:
        if args.bucket is None and args.verdict is None:
            parser.error("provide --bucket, --verdict, or --clear")
        result = apply_ticket_state(
            client,
            args.issue_key,
            bucket=args.bucket,
            verdict=args.verdict,
            reason=args.reason,
            flagged=args.flag,
            dry_run=args.dry_run,
        )

    fields = result["fields"]
    labels = fields["labels"]
    flagged = fields[FLAGGED_FIELD] is not None
    mode = "dry-run" if result["dry_run"] else "applied"
    print(f"{mode}: {result['issue_key']}")
    print(f"  labels: {labels}")
    print(f"  flagged: {flagged}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
