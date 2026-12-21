from pathlib import Path
import importlib.util
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "no-claude-hygiene.yml"
SCRIPT_PATH = REPO_ROOT / ".github" / "scripts" / "check_no_claude_hygiene.py"
LICENSE_PATH = REPO_ROOT / "LICENSE"


def _load_checker():
    assert SCRIPT_PATH.is_file(), f"Missing hygiene checker script: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("check_no_claude_hygiene", SCRIPT_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_no_claude_hygiene"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_workflow_exists_and_is_reusable():
    assert WORKFLOW_PATH.is_file(), f"Missing org hygiene workflow: {WORKFLOW_PATH}"
    text = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "workflow_call:" in text
    assert "pull_request:" in text
    assert "push:" in text
    assert "check_no_claude_hygiene.py" in text


def test_checker_rejects_claude_author_and_trailers():
    mod = _load_checker()
    bad_author = mod.check_commit_metadata(
        author_name="Claude",
        author_email="noreply@anthropic.com",
        committer_name="frynetworks",
        committer_email="307862181+frynetworks@users.noreply.github.com",
        message="feat: update",
    )
    assert bad_author, "Expected Claude author to be rejected"

    bad_trailer = mod.check_commit_metadata(
        author_name="frynetworks",
        author_email="307862181+frynetworks@users.noreply.github.com",
        committer_name="frynetworks",
        committer_email="307862181+frynetworks@users.noreply.github.com",
        message="fix: patch\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>\n",
    )
    assert bad_trailer, "Expected Claude Co-Authored-By trailer to be rejected"

    bad_pr = mod.check_pr_text(
        title="Update config",
        body="Generated with Claude Code",
    )
    assert bad_pr, "Expected Claude Code PR attribution to be rejected"


def test_checker_accepts_clean_org_commit():
    mod = _load_checker()
    ok_commit = mod.check_commit_metadata(
        author_name="frynetworks",
        author_email="307862181+frynetworks@users.noreply.github.com",
        committer_name="frynetworks",
        committer_email="307862181+frynetworks@users.noreply.github.com",
        message="chore: add org-wide commit hygiene check",
    )
    assert ok_commit == []

    ok_pr = mod.check_pr_text(
        title="chore: harden workflow",
        body="Adds forward-only commit hygiene checks.",
    )
    assert ok_pr == []


def test_license_is_mit_plus_no_claude():
    text = LICENSE_PATH.read_text(encoding="utf-8")
    assert "MIT + NO CLAUDE License" in text
    assert "Copyright (c) 2026 Fry Networks" in text
    assert "NO CLAUDE ADDENDUM" in text
    assert "Anthropic" in text
    assert "Claude Code" in text
