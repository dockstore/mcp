#!/usr/bin/env python3
#    Copyright 2026 OICR and UCSC
#
#    Licensed under the Apache License, Version 2.0 (the "License");
#    you may not use this file except in compliance with the License.
#    You may obtain a copy of the License at
#
#        http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS,
#    WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#    See the License for the specific language governing permissions and
#    limitations under the License.
"""Fetch the agent skills this server serves from dockstore/agent-skills.

That repository is the single source of the skills. The server serves whatever this script leaves in
``src/dockstore_mcp/skills/`` (git-ignored, and shipped in the wheel and the Docker image), pinned to
``AGENT_SKILLS_REF`` so every build is reproducible. Bump the pin to pick up a new version of a skill.

Uses only the standard library, so the Docker build can run it before anything is installed.
"""

import argparse
import io
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

AGENT_SKILLS_REPO = "dockstore/agent-skills"
#: Commit (preferably) or tag to fetch. TODO: move to a commit on the default branch once SEAB-7802's PR merges.
AGENT_SKILLS_REF = "ac702fb43983eedc22ca2993672121000d72ff6d"

#: Directory in the repository that holds one folder per skill.
SOURCE_DIR = "skills"
TARGET = Path(__file__).resolve().parent.parent / "src" / "dockstore_mcp" / "skills"

#: Guards against a corrupt or hostile archive; the MCP skills extension caps a skill at 16 MiB and 512 files.
MAX_BYTES = 16 * 1024 * 1024
MAX_FILES = 512


def fetch(repo: str, ref: str) -> bytes:
    url = f"https://codeload.github.com/{repo}/tar.gz/{ref}"
    with urllib.request.urlopen(url, timeout=60) as response:
        data: bytes = response.read(MAX_BYTES * 4)
    return data


def extract(archive: bytes, target: Path) -> list[str]:
    """Replace ``target`` with the archive's ``skills/`` tree, returning the skill names found."""
    files: dict[PurePosixPath, bytes] = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar:
            # Members look like "<repo>-<ref>/skills/<name>/SKILL.md"; the first segment is GitHub's wrapper.
            parts = PurePosixPath(member.name).parts[1:]
            if not member.isfile() or parts[:1] != (SOURCE_DIR,) or len(parts) < 3:
                continue
            if ".." in parts or any(part.startswith("/") for part in parts):
                raise SystemExit(f"Refusing unsafe path in archive: {member.name}")
            extracted = tar.extractfile(member)
            assert extracted is not None
            content = extracted.read()
            total += len(content)
            files[PurePosixPath(*parts[1:])] = content
    if not files or len(files) > MAX_FILES or total > MAX_BYTES:
        raise SystemExit(f"Unexpected archive contents: {len(files)} files, {total} bytes under {SOURCE_DIR}/")

    skills = sorted({path.parts[0] for path in files})
    missing = [name for name in skills if PurePosixPath(name, "SKILL.md") not in files]
    if missing:
        raise SystemExit(f"Skills without a SKILL.md: {', '.join(missing)}")

    staging = target.with_name(target.name + ".tmp")
    shutil.rmtree(staging, ignore_errors=True)
    for path, content in files.items():
        destination = staging.joinpath(*path.parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    shutil.rmtree(target, ignore_errors=True)
    staging.rename(target)
    return skills


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=AGENT_SKILLS_REPO)
    parser.add_argument("--ref", default=AGENT_SKILLS_REF, help="commit, tag or branch (default: the pinned commit)")
    args = parser.parse_args()
    skills = extract(fetch(args.repo, args.ref), TARGET)
    print(f"Synced {', '.join(skills)} from {args.repo}@{args.ref} into {TARGET}", file=sys.stderr)


if __name__ == "__main__":
    main()
