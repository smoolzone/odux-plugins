"""Validate the portable (Agent Plugins) packaging and the skills' frontmatter, with no external tools.

The portable package is the Agent Plugins 1.0 layout (https://agent-plugins.org): a root ``plugin.json``, a root
``mcp.json`` and a ``skills/`` directory. These tests keep the portable copy consistent with the Claude Code manifest
(same version) and make sure no credential ever lands in the portable MCP config — the spec forbids secrets in
configured headers, so authentication stays client-managed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGINS = REPO / "plugins"

AGENT_PLUGINS_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
MCP_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"

# The Agent Plugins plugin-name pattern: lowercase alphanumeric, hyphens and dots, no leading/trailing/--/.. .
PLUGIN_NAME_RE = re.compile(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
# The Agent Skills skill-name pattern: lowercase alphanumeric and single hyphens.
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_social_pro_has_a_portable_manifest() -> None:
    manifest = _load_json(PLUGINS / "social-pro" / "plugin.json")
    assert manifest["$schema"] == AGENT_PLUGINS_SCHEMA
    assert manifest["name"] == "odux-social-pro"
    assert PLUGIN_NAME_RE.fullmatch(manifest["name"])
    assert manifest["version"]
    assert manifest["description"]
    assert manifest["license"] == "MIT"
    assert manifest["repository"]


def test_social_pro_has_a_portable_mcp_config_without_secrets() -> None:
    mcp = _load_json(PLUGINS / "social-pro" / "mcp.json")
    assert mcp["$schema"] == MCP_SCHEMA
    server = mcp["mcpServers"]["odux-social"]
    assert server["type"] == "streamable-http"
    assert server["url"].startswith("https://")
    # The portable spec forbids credentials in configured headers; the token stays client-managed.
    assert "authorization" not in {header.lower() for header in server.get("headers", {})}


def test_social_pro_versions_match_between_manifests() -> None:
    portable = _load_json(PLUGINS / "social-pro" / "plugin.json")
    claude = _load_json(PLUGINS / "social-pro" / ".claude-plugin" / "plugin.json")
    assert portable["version"] == claude["version"]


def _skill_frontmatter(skill: Path) -> dict[str, str]:
    text = skill.read_text(encoding="utf-8")
    assert text.startswith("---"), f"{skill} must start with YAML frontmatter"
    _, frontmatter, _ = text.split("---", 2)
    fields: dict[str, str] = {}
    for line in frontmatter.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def test_every_skill_has_valid_agent_skills_frontmatter() -> None:
    for plugin in ("social", "social-pro"):
        skills_dir = PLUGINS / plugin / "skills"
        skills = sorted(skills_dir.glob("*/SKILL.md"))
        assert skills, f"{plugin} has no skills"
        for skill in skills:
            frontmatter = _skill_frontmatter(skill)
            name = frontmatter.get("name", "")
            assert name, f"{skill}: missing name"
            assert SKILL_NAME_RE.fullmatch(name), f"{skill}: name {name!r} is not kebab-case"
            assert name == skill.parent.name, f"{skill}: name {name!r} must match the folder {skill.parent.name!r}"
            assert frontmatter.get("description"), f"{skill}: missing description"
