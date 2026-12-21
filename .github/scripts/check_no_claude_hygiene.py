#!/usr/bin/env python3
"""Forward-only commit and PR hygiene checker blocking Anthropic/Claude authorship and trailers."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from typing import List

FORBIDDEN_IDENTITY_RE = re.compile(
    r"(noreply@anthropic\.com|@anthropic\.com|\bclaude\b|\banthropic\b)",
    re.IGNORECASE,
)

FORBIDDEN_TRAILER_RE = re.compile(
    r"(?im)^\s*(co-authored-by|signed-off-by|authored-by|generated-by|assisted-by)\s*:.*(claude|anthropic|noreply@anthropic\.com)",
)

FORBIDDEN_ATTRIBUTION_RE = re.compile(
    r"(?i)(generated\s+(with|by)\s+claude|claude\s+code|noreply@anthropic\.com|co-authored-by\s*:\s*.*(claude|anthropic))",
)


def check_commit_metadata(
    author_name: str,
    author_email: str,
    committer_name: str,
    committer_email: str,
    message: str,
    sha: str = "HEAD",
) -> List[str]:
    violations: List[str] = []
    for label, value in (
        ("author_name", author_name),
        ("author_email", author_email),
        ("committer_name", committer_name),
        ("committer_email", committer_email),
    ):
        if FORBIDDEN_IDENTITY_RE.search(value or ""):
            violations.append(f"{sha}: forbidden {label}: {value!r}")
    if FORBIDDEN_TRAILER_RE.search(message or ""):
        violations.append(f"{sha}: forbidden Claude/Anthropic commit trailer in message")
    if FORBIDDEN_ATTRIBUTION_RE.search(message or ""):
        violations.append(f"{sha}: forbidden Claude/Anthropic attribution in message")
    return violations


def check_pr_text(title: str, body: str) -> List[str]:
    violations: List[str] = []
    if FORBIDDEN_ATTRIBUTION_RE.search(title or ""):
        violations.append("PR title contains forbidden Claude/Anthropic attribution")
    if FORBIDDEN_TRAILER_RE.search(body or "") or FORBIDDEN_ATTRIBUTION_RE.search(body or ""):
        violations.append("PR body contains forbidden Claude/Anthropic trailer or attribution")
    return violations


def check_git_range(rev_range: str, repo_dir: str = ".") -> List[str]:
    fmt = "%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e"
    res = subprocess.run(
        ["git", "-C", repo_dir, "log", f"--format={fmt}", rev_range],
        capture_output=True,
        text=True,
        check=True,
    )
    violations: List[str] = []
    for entry in res.stdout.split("\x1e"):
        entry = entry.strip("\n")
        if not entry:
            continue
        parts = entry.split("\x1f", 5)
        if len(parts) != 6:
            continue
        sha, an, ae, cn, ce, msg = parts
        violations.extend(check_commit_metadata(an, ae, cn, ce, msg, sha=sha[:12]))
    return violations


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Enforce forward-only no-Claude commit/PR hygiene.")
    parser.add_argument("--range", dest="rev_range", default="HEAD~1..HEAD", help="Git revision range to inspect")
    parser.add_argument("--repo", default=".", help="Path to git repository")
    parser.add_argument("--pr-title", default=os.environ.get("PR_TITLE", ""), help="Pull request title")
    parser.add_argument("--pr-body", default=os.environ.get("PR_BODY", ""), help="Pull request body")
    args = parser.parse_args(argv)

    violations: List[str] = []
    try:
        violations.extend(check_git_range(args.rev_range, repo_dir=args.repo))
    except subprocess.CalledProcessError:
        violations.extend(check_git_range("-n1", repo_dir=args.repo))

    if args.pr_title or args.pr_body:
        violations.extend(check_pr_text(args.pr_title, args.pr_body))

    if violations:
        for v in violations:
            print(f"HYGIENE VIOLATION: {v}", file=sys.stderr)
        return 1
    print("No-Claude commit/PR hygiene check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
