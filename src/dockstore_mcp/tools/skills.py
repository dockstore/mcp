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
"""Serves the agent skills as MCP resources.

The skills come from dockstore/agent-skills, fetched into ``dockstore_mcp/skills`` at build time by
``scripts/sync_skills.py``. Each skill is readable at ``skill://<name>/SKILL.md``; clients that understand the MCP
skills extension, or simply read resources, can load it from there.
"""

import logging
from pathlib import Path

from fastmcp import FastMCP
from fastmcp.skills.provider import SkillsDirectoryProvider

from dockstore_mcp.api import DockstoreApi
from dockstore_mcp.config import Settings

__all__ = ["SKILLS_DIR", "instructions", "register"]

logger = logging.getLogger(__name__)

#: Where ``scripts/sync_skills.py`` puts the skills.
SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"


def register(mcp: FastMCP, settings: Settings, api: DockstoreApi) -> None:
    """Serve every skill under ``SKILLS_DIR``; a source checkout that hasn't synced them just has none."""
    if not SKILLS_DIR.is_dir():
        logger.warning("No agent skills found at %s; run `make sync-skills` to serve them", SKILLS_DIR)
        return
    mcp.add_provider(SkillsDirectoryProvider(roots=SKILLS_DIR))


def instructions() -> str:
    """A sentence for the server's instructions pointing at the skills served, or nothing when there are none."""
    uris = sorted(f"skill://{main.parent.name}/SKILL.md" for main in SKILLS_DIR.glob("*/SKILL.md"))
    if not uris:
        return ""
    return f"\nAgent skills that explain how to use these tools well are served at: {', '.join(uris)}\n"
