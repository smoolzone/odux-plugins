# Changelog

All notable changes to the `social-pro` plug-in are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

## [0.2.0] - 2026-12-06

### Added

- A portable [Agent Plugins](https://agent-plugins.org) package: a root `plugin.json` and a root `mcp.json`, so the same
  four skills and the `odux-social` MCP server install on any Agent Plugins client (Codex, Cursor, VS Code / GitHub
  Copilot) in addition to Claude Code.
- An "Install on other clients" section in the README: how to add the `odux-social` MCP server and paste your token on
  each client. The token is never stored in the package.

## [0.1.0] - 2026-12-05

### Added

- First release: four skills (`social-pro-draft`, `social-pro-queue`, `social-pro-approval`,
  `social-pro-report`) and the remote `odux-social` MCP server; no hooks and no scripts, so there is nothing to run
  locally.
