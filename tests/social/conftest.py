"""Shared fixtures for the social plug-in tests: run the CLI and the guard as Claude Code would."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "social"
SCRIPTS = PLUGIN / "scripts"
CLI = SCRIPTS / "social_cli.py"
GUARD = SCRIPTS / "social" / "guard.py"

# Make the ``social`` package importable for the unit tests that import it directly.
sys.path.insert(0, str(SCRIPTS))


@pytest.fixture
def cli(tmp_path: Path):
    """Run ``social_cli.py`` as a subprocess, in ``tmp_path`` with the content dir set to "."."""

    def run(*args: str, content_dir: str = ".", cwd: Path | None = None,
            extra_env: dict | None = None) -> subprocess.CompletedProcess:
        # SOCIAL_NO_OPEN stops handoff from touching the real clipboard/browser during tests.
        # SOCIAL_NO_CONFIRM stands in for a human who has reviewed the post; the confirmation tests unset it.
        env = {**os.environ, "CLAUDE_PLUGIN_OPTION_CONTENT_DIR": content_dir,
               "SOCIAL_NO_OPEN": "1", "SOCIAL_NO_CONFIRM": "1"}
        env.update(extra_env or {})
        return subprocess.run(  # noqa: S603 - this interpreter and the plug-in's own script
            [sys.executable, str(CLI), *args],
            cwd=str(cwd or tmp_path),
            env=env,
            stdin=subprocess.DEVNULL,  # never a TTY: the confirmation gate must fail closed in tests
            capture_output=True,
            text=True,
        )

    return run


@pytest.fixture
def guard(tmp_path: Path):
    """Run ``guard.py`` with a Bash call on stdin, exactly as the hook does."""

    def run(command: str = "", *, cwd: Path | None = None, raw: str | None = None) -> subprocess.CompletedProcess:
        call = raw if raw is not None else json.dumps(
            {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd or tmp_path), "session_id": "s-1"}
        )
        env = {**os.environ, "CLAUDE_PLUGIN_OPTION_CONTENT_DIR": "."}
        return subprocess.run(  # noqa: S603 - this interpreter and the plug-in's own script
            [sys.executable, str(GUARD)], input=call, capture_output=True, text=True, env=env
        )

    return run


def write_queue(path: Path, posts: list[dict]) -> None:
    """Write a minimal valid queue.json at ``path``."""
    path.write_text(json.dumps({"version": 1, "posts": posts}), encoding="utf-8")
