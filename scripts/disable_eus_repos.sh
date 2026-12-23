#!/bin/bash
# Prepare subscription-manager repos for Konflux / RHAI RHEL 9.9 builds.
#
# Entitlements often enable *-eus-* repos whose CDN paths 404
# (…/eus/rhel9/9/…/repomd.xml). Disable those and enable non-EUS BaseOS /
# AppStream so later dnf calls are not left with only RHEL AI plus the
# includepkgs-filtered ubi9-security-tools.repo (which filters packages like
# perl). Texlive installs may still pin --releasever separately.
#
# Safe no-op when subscription-manager is absent (e.g. plain UBI).

set -Eeuxo pipefail

if ! command -v subscription-manager &>/dev/null; then
    echo "subscription-manager not found; skipping EUS repo switch."
    exit 0
fi

subscription-manager identity &>/dev/null && subscription-manager refresh \
    || echo "No identity, skipping refresh."

subscription-manager repos --disable='*-eus-*' || true

_rh_arch="$(uname -m)"
subscription-manager repos \
    --enable="rhel-9-for-${_rh_arch}-baseos-rpms" \
    --enable="rhel-9-for-${_rh_arch}-appstream-rpms" \
    || true
