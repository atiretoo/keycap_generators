#!/usr/bin/env python3
"""Check tracked forks against their upstream repositories via GitHub CLI."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

LABEL_NAME = "upstream-watchdog"
ISSUE_TITLE = "Upstream updates available"
MARKER_RE = re.compile(r"<!--\s*upstream-shas:\s*(.*?)\s*-->")


def run_gh(args: list[str], input_text: str | None = None) -> str:
    """Run a gh CLI command and return stdout, raising RuntimeError on failure."""
    proc = subprocess.run(
        ["gh", *args],
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"gh {' '.join(args)} failed (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    return proc.stdout


def compare_repo(entry: dict) -> dict:
    """Compare fork default branch against upstream default branch via GitHub API."""
    fork_owner = entry["fork"].split("/")[0]
    upstream_owner = entry["upstream"].split("/")[0]
    branch = entry["default_branch"]
    endpoint = (
        f"repos/{entry['upstream']}/compare/"
        f"{fork_owner}:{branch}...{upstream_owner}:{branch}"
    )
    data = json.loads(run_gh(["api", endpoint]))
    commits = []
    for item in data.get("commits", [])[:15]:
        commit_info = item.get("commit", {})
        author_date = (commit_info.get("author", {}).get("date") or "")[:10]
        message_line = (commit_info.get("message") or "").splitlines()[0]
        commits.append(
            {
                "sha": item.get("sha", ""),
                "short_sha": item.get("sha", "")[:7],
                "date": author_date,
                "message": message_line,
                "url": item.get("html_url", ""),
            }
        )

    latest_sha = ""
    if data.get("commits"):
        latest_sha = data["commits"][-1].get("sha", "")[:12]

    return {
        "name": entry["name"],
        "fork": entry["fork"],
        "upstream": entry["upstream"],
        "branch": branch,
        "license": entry.get("license", ""),
        "status": data.get("status", "unknown"),
        "ahead_by": int(data.get("ahead_by", 0)),
        "behind_by": int(data.get("behind_by", 0)),
        "html_url": data.get("html_url", ""),
        "commits": commits,
        "latest_sha": latest_sha,
    }


def build_report(results: list[dict]) -> tuple[str, str]:
    """Build the Markdown report and upstream-SHA fingerprint."""
    lines = [
        "## Upstream Fork Watchdog Report",
        "",
        "| Repository | Branch | License | Status | Upstream New | Fork Only | Compare |",
        "| :--- | :--- | :--- | :--- | ---: | ---: | :--- |",
    ]
    shas = []
    for r in results:
        compare_link = f"[diff]({r['html_url']})" if r["html_url"] else "-"
        lines.append(
            f"| `{r['name']}` | `{r['branch']}` | {r['license']} | `{r['status']}` | "
            f"{r['ahead_by']} | {r['behind_by']} | {compare_link} |"
        )
        if r["ahead_by"] > 0:
            shas.append(f"{r['name']}={r['latest_sha']}")

    for r in results:
        if r["ahead_by"] > 0:
            lines.extend(
                [
                    "",
                    f"### `{r['name']}` ({r['ahead_by']} new upstream commit(s))",
                ]
            )
            for c in r["commits"]:
                lines.append(
                    f"- [`{c['short_sha']}`]({c['url']}) ({c['date']}) {c['message']}"
                )
            if r["ahead_by"] > len(r["commits"]):
                lines.append(
                    f"- ...and {r['ahead_by'] - len(r['commits'])} more commit(s) in [full diff]({r['html_url']})."
                )

    fingerprint = ",".join(shas)
    lines.extend(["", f"<!-- upstream-shas: {fingerprint} -->"])
    return "\n".join(lines) + "\n", fingerprint


def write_step_summary(markdown: str) -> None:
    """Append Markdown summary to GITHUB_STEP_SUMMARY if running in Actions."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(markdown + "\n")


def repo_flags(repo_slug: str | None) -> list[str]:
    return ["--repo", repo_slug] if repo_slug else []


def sync_tracking_issue(
    results: list[dict], markdown: str, fingerprint: str, repo_slug: str | None
) -> None:
    """Create, update, or close the upstream-watchdog tracking issue."""
    r_flags = repo_flags(repo_slug)
    run_gh(
        [
            "label",
            "create",
            LABEL_NAME,
            "--description",
            "Automated upstream fork monitoring",
            "--color",
            "0E8A16",
            "--force",
            *r_flags,
        ]
    )

    existing_raw = run_gh(
        [
            "issue",
            "list",
            "--label",
            LABEL_NAME,
            "--state",
            "open",
            "--json",
            "number,body",
            "--limit",
            "1",
            *r_flags,
        ]
    )
    existing = json.loads(existing_raw)
    has_updates = any(r["ahead_by"] > 0 for r in results)

    if has_updates:
        if not existing:
            run_gh(
                [
                    "issue",
                    "create",
                    "--title",
                    ISSUE_TITLE,
                    "--label",
                    LABEL_NAME,
                    "--body-file",
                    "-",
                    *r_flags,
                ],
                input_text=markdown,
            )
            print("Created new upstream-watchdog tracking issue.")
        else:
            issue_num = str(existing[0]["number"])
            prev_body = existing[0].get("body") or ""
            prev_match = MARKER_RE.search(prev_body)
            prev_fingerprint = prev_match.group(1).strip() if prev_match else ""

            run_gh(
                [
                    "issue",
                    "edit",
                    issue_num,
                    "--body-file",
                    "-",
                    *r_flags,
                ],
                input_text=markdown,
            )
            if fingerprint != prev_fingerprint:
                run_gh(
                    [
                        "issue",
                        "comment",
                        issue_num,
                        "--body",
                        "New upstream commits detected. The report above has been updated.",
                        *r_flags,
                    ]
                )
            print(f"Updated upstream-watchdog tracking issue #{issue_num}.")
    elif existing:
        issue_num = str(existing[0]["number"])
        run_gh(
            [
                "issue",
                "close",
                issue_num,
                "--comment",
                "All tracked forks are now up to date with upstream. Closing issue.",
                *r_flags,
            ]
        )
        print(f"Closed upstream-watchdog tracking issue #{issue_num}.")
    else:
        print("All tracked forks are up to date; no open tracking issue.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        default="scripts/repos.json",
        help="Path to repos.json manifest",
    )
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY"),
        help="Target GitHub repository (owner/name) for issue updates",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print report without creating or updating GitHub issues",
    )
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    watched = [e for e in manifest if e.get("watch_upstream", True)]
    results = [compare_repo(entry) for entry in watched]
    markdown, fingerprint = build_report(results)
    write_step_summary(markdown)

    if args.dry_run:
        print(markdown)
        return 0

    sync_tracking_issue(results, markdown, fingerprint, args.repo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
