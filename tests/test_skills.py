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
"""Tests for serving agent skills as resources."""

from pathlib import Path
from typing import Any

import pytest
from fastmcp import Client, FastMCP
from fastmcp.skills.client import SkillsClientExtension

from dockstore_mcp.config import Settings
from dockstore_mcp.server import create_server
from dockstore_mcp.tools import skills


def _client_for(skills_dir: Path, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Client[Any]:
    monkeypatch.setattr(skills, "SKILLS_DIR", skills_dir)
    return Client(create_server(settings))


async def test_a_skill_is_served_as_resources(
    tmp_path: Path, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    skill = tmp_path / "skills" / "demo"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: demo\ndescription: A demo.\n---\n\n# Demo\n", encoding="utf-8")
    (skill / "notes.md").write_text("Extra.", encoding="utf-8")

    async with _client_for(tmp_path / "skills", settings, monkeypatch) as client:
        uris = {str(resource.uri) for resource in await client.list_resources()}
        main = await client.read_resource("skill://demo/SKILL.md")
        extra = await client.read_resource("skill://demo/notes.md")

    assert "skill://demo/SKILL.md" in uris
    assert "# Demo" in getattr(main[0], "text", "")
    assert getattr(extra[0], "text", "") == "Extra."


async def test_no_skills_directory_just_means_no_skills(
    tmp_path: Path, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _client_for(tmp_path / "missing", settings, monkeypatch) as client:
        assert not [r for r in await client.list_resources() if str(r.uri).startswith("skill://")]
        assert await client.list_tools()  # the tools are unaffected


@pytest.mark.skipif(not skills.SKILLS_DIR.is_dir(), reason="run `make sync-skills` first")
async def test_the_dockstore_skill_is_served(client: Client[Any]) -> None:
    async with client:
        result = await client.read_resource("skill://dockstore/SKILL.md")
    text = getattr(result[0], "text", "")
    assert text.startswith("---\nname: dockstore\n")
    assert "search_entries" in text


@pytest.mark.skipif(not skills.SKILLS_DIR.is_dir(), reason="run `make sync-skills` first")
async def test_the_skill_is_listed_through_the_skills_extension(server: FastMCP) -> None:
    async with Client(server, extensions=[SkillsClientExtension()]) as client:
        listed = await client.list_skills()
    assert [skill.uri for skill in listed] == ["skill://dockstore/SKILL.md"]


async def test_the_instructions_point_at_the_skills(
    tmp_path: Path, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "skills" / "demo").mkdir(parents=True)
    (tmp_path / "skills" / "demo" / "SKILL.md").write_text(
        "---\nname: demo\ndescription: A demo.\n---\n", encoding="utf-8"
    )
    monkeypatch.setattr(skills, "SKILLS_DIR", tmp_path / "skills")
    assert "skill://demo/SKILL.md" in (create_server(settings).instructions or "")

    monkeypatch.setattr(skills, "SKILLS_DIR", tmp_path / "missing")
    assert "skill://" not in (create_server(settings).instructions or "")
