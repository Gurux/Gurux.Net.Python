# --------------------------------------------------------------------------
# Gurux Ltd
#
# Copyright (c) Gurux Ltd.
#
# This file is part of Gurux Device Framework.
#
# Commit: $Format:%H$
# Date:   $Format:%cI$
#
# This software is available under either of the following licenses:
#
# 1. GNU General Public License, version 2 only (GPL-2.0-only).
#    See the LICENSE file included with this distribution.
#
# 2. A commercial license granted by Gurux Ltd under a separate written
#    agreement. Use under this option requires a valid commercial license
#    and is governed by the terms of that agreement.
#
# If you have not obtained a commercial license from Gurux Ltd,
# use of this software is governed by GPL-2.0-only.
#
# Commercial licensing: https://www.gurux.fi/
#
# SPDX-License-Identifier: GPL-2.0-only OR LicenseRef-Gurux-Commercial
# --------------------------------------------------------------------------

"""Prepare one immutable PyPI release for a master push in GitHub Actions."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

SETUP = Path("Development/setup.py")
"""Only this file's distribution version is modified."""

VERSION = re.compile(rb"""(?m)^(\s*version\s*=\s*["'])(\d+\.\d+)\.(\d+)(["']\s*,)""")
"""Match a literal three-component setup version, excluding dependencies."""


def git(*args: str, cwd: Path = Path(".")) -> str:
    """Run a checked Git command and return its text output."""
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def version(data: bytes, project: str) -> tuple[str, int]:
    """Require the intended distribution and exactly one numeric version."""
    names = re.findall(rb"""(?m)^\s*name\s*=\s*["']([^"']+)["']""", data)
    if names != [project.replace("-", "_").encode()]:
        raise ValueError(f"Unexpected distribution in {SETUP}")
    [match] = VERSION.finditer(data)
    return match[2].decode(), int(match[3])


def published(project: str) -> dict:
    """Read PyPI release files. Network and registry failures stop the release."""
    with urlopen(f"https://pypi.org/pypi/{project}/json", timeout=30) as response:
        return json.load(response)["releases"]


def next_version(line: str, patch: int, tags: dict, releases: dict) -> str:
    """Increment the greatest patch on the active release line exactly once."""
    pattern = re.compile(re.escape(line) + r"\.(\d+)")
    for name in [
        *releases,
        *(tag.removeprefix("v") for tag in tags if tag.startswith("v")),
    ]:
        if match := pattern.fullmatch(name):
            patch = max(patch, int(match[1]))
    return f"{line}.{patch + 1}"


def bump(tree: Path, parent: str, number: str, source: str) -> str:
    """Create a version-only commit on parent in the disposable worktree."""
    git("checkout", "--detach", parent, cwd=tree)
    path = tree / SETUP
    data = path.read_bytes()
    path.write_bytes(VERSION.sub(lambda m: m[1] + number.encode() + m[4], data))
    git(
        "commit",
        "-m",
        f"Version {number}",
        "-m",
        f"PyPI-Release-For: master@{source}",
        "--",
        SETUP.as_posix(),
        cwd=tree,
    )
    return git("rev-parse", "HEAD", cwd=tree)


def build(tree: Path, output: Path, project: str, number: str) -> None:
    """Build both formats, check package metadata before pushing."""
    python = sys.executable
    dev = tree / "Development"
    subprocess.run(
        [python, "-m", "build", "--outdir", str(output)], cwd=dev, check=True
    )
    name = project.replace("-", "_")
    wheel = output / f"{name}-{number}-py3-none-any.whl"
    archive = output / f"{name}-{number}.tar.gz"
    if set(output.iterdir()) != {wheel, archive}:
        raise ValueError("Unexpected release artifacts")
    subprocess.run(
        [python, "-m", "twine", "check", "--strict", str(wheel), str(archive)],
        check=True,
    )

def prepare(project: str, source: str, destination: Path) -> str:
    """Build the pushed SHA, preserve newer master changes and retry racing updates.

    Return the reserved version. A rerun reuses its annotated tag and copies only
    files still absent from PyPI. A rejected atomic push never rewrites history.
    """
    branch = "refs/heads/master"
    marker = f"PyPI-Release-For: master@{source}"
    for attempt in range(5):
        git("fetch", "--tags", "origin", branch)
        head = git("rev-parse", "FETCH_HEAD")
        tags = {}
        for row in git(
            "for-each-ref", "--format=%(refname:strip=2) %(subject)", "refs/tags/v*"
        ).splitlines():
            tag, _, subject = row.partition(" ")
            tags[tag] = subject
        releases = published(project)
        previous = [tag for tag, subject in tags.items() if subject == marker]
        if previous:
            [tag] = previous
            number = tag[1:]
            commit = git("rev-parse", f"refs/tags/{tag}^{{commit}}")
            if git("rev-parse", f"{commit}^") != source:
                raise ValueError("Recorded release has a different source")
        else:
            git("merge-base", "--is-ancestor", source, head)
            line, patch = version(
                git("show", f"{source}:{SETUP.as_posix()}").encode(), project
            )
            active, latest = version(
                git("show", f"{head}:{SETUP.as_posix()}").encode(), project
            )
            if active != line:
                raise ValueError("The release line changed on master")
            number = next_version(line, max(patch, latest), tags, releases)
            tag = f"v{number}"
        existing = {item["filename"] for item in releases.get(number, [])}
        if (
            previous
            and any(f.endswith(".whl") for f in existing)
            and any(f.endswith(".tar.gz") for f in existing)
        ):
            return number
        with tempfile.TemporaryDirectory() as temp:
            tree = Path(temp) / "source"
            output = Path(temp) / "packages"
            git(
                "worktree", "add", "--detach", str(tree), commit if previous else source
            )
            try:
                if not previous:
                    commit = bump(tree, source, number, source)
                build(tree, output, project, number)
                if not previous:
                    tip = commit if head == source else bump(tree, head, number, source)
                    git("tag", "-a", tag, commit, "-m", marker)
                    try:
                        git(
                            "push",
                            "--atomic",
                            "origin",
                            f"{tip}:{branch}",
                            f"refs/tags/{tag}",
                        )
                    except subprocess.CalledProcessError:
                        # Only remove the unconfirmed tag in this disposable runner.
                        git("tag", "-d", tag)
                        if attempt == 4:
                            raise
                        continue
                destination.mkdir()
                for path in output.iterdir():
                    if path.name not in existing:
                        shutil.copy2(path, destination)
                return number
            finally:
                git("worktree", "remove", "--force", str(tree))
    raise RuntimeError("Unable to reserve release")


def main() -> None:
    """Run only for the checked-out master push and expose publication outputs."""
    source = os.environ["GITHUB_SHA"]
    if (
        os.environ.get("GITHUB_REF") != "refs/heads/master"
        or git("rev-parse", "HEAD") != source
    ):
        raise RuntimeError("Expected the exact master push")
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    destination = Path(os.environ["RUNNER_TEMP"]) / "pypi-dist"
    project = os.environ["PROJECT"]
    number = prepare(project, source, destination)
    upload = destination.exists() and any(destination.iterdir())
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        print(f"upload={str(upload).lower()}", file=stream)
        print(f"version={number}", file=stream)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
        print(
            f"{project} v{number} from {source}. Upload required: {upload}", file=stream
        )


if __name__ == "__main__":
    main()
