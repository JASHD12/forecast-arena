"""The mirror skips runs that published no site instead of failing (found 2026-12-05, run #23).

A gated no-op `evening` run has no `github-pages` artifact. The old guard `test -n "$URL" && ...`
does not stop a `set -e` script when the first test fails, so `gh api ""` wrote `{}` to pages.zip
and `unzip` failed. The guard is now an `if`, and the AWS steps run only after a site download.
"""

from pathlib import Path

import yaml

TEXT = (Path(__file__).resolve().parents[2] / ".github/workflows/aws-mirror.yml").read_text("utf-8")


def test_no_and_list_guard_that_set_e_ignores() -> None:
    assert 'test -n "$URL" &&' not in TEXT


def test_missing_artifact_skips_on_workflow_run_and_fails_on_dispatch() -> None:
    assert '[ "$EVENT" = workflow_run ]' in TEXT and "found=false" in TEXT and "exit 1" in TEXT


def test_aws_steps_run_only_when_a_site_was_downloaded() -> None:
    steps = yaml.safe_load(TEXT)["jobs"]["mirror"]["steps"]
    by_name = {s.get("name") or s.get("uses", "").split("@")[0]: s for s in steps}
    guard = "${{ steps.pages.outputs.found == 'true' }}"
    assert by_name["aws-actions/configure-aws-credentials"]["if"] == guard
    assert by_name["Upload to S3 and invalidate CloudFront"]["if"] == guard
    assert by_name["Download the Pages artifact of the run"]["id"] == "pages"
