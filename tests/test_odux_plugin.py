"""The ODUX plug-in, tested from the outside: the hook as Claude Code runs it (JSON on stdin), and odux_read against
a fake gateway. Standard library and pytest only.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "odux"
HOOK = PLUGIN / "scripts" / "guard_read.py"
READ = PLUGIN / "scripts" / "odux_read.py"


def _hook(call: dict[str, Any], *, worker: str = "deepseek-flash", min_lines: str = "350") -> dict[str, Any] | None:
    env = {
        "PATH": os.environ["PATH"],
        "CLAUDE_PLUGIN_ROOT": str(PLUGIN),
        "CLAUDE_PLUGIN_OPTION_WORKER_MODEL": worker,
        "CLAUDE_PLUGIN_OPTION_GATEWAY_URL": "http://127.0.0.1:8787/v1",
        "CLAUDE_PLUGIN_OPTION_MIN_LINES": min_lines,
    }
    done = subprocess.run(  # noqa: S603 - this interpreter and the plug-in's own script
        [sys.executable, str(HOOK)], input=json.dumps(call), capture_output=True, text=True, env=env, check=True
    )
    return json.loads(done.stdout) if done.stdout.strip() else None


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "big.py").write_text("x = 1\n" * 1200)
    (tmp_path / "small.py").write_text("x = 1\n" * 20)
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\0" + b"\n" * 5000)
    (tmp_path / "blob.dat").write_bytes(b"\0\1" + b"\n" * 5000)  # binary, under no name the hook knows
    return tmp_path


def _read(project: Path, path: str, **extra: Any) -> dict[str, Any]:
    return {"tool_name": "Read", "tool_input": {"file_path": path, **extra}, "cwd": str(project), "session_id": "s-1"}


def _bash(project: Path, command: str) -> dict[str, Any]:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(project), "session_id": "s-1"}


def test_a_whole_read_of_a_big_file_is_refused_with_the_command_to_run(project: Path) -> None:
    out = _hook(_read(project, "big.py"))
    assert out is not None
    decision = out["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse" and decision["permissionDecision"] == "deny"
    reason = decision["permissionDecisionReason"]
    assert "big.py is 1,200 lines" in reason
    assert str(READ) in reason and "--model deepseek-flash" in reason and "--run s-1" in reason
    assert "offset and limit" in reason


def test_absolute_paths_are_read_as_given(project: Path) -> None:
    assert _hook(_read(project, str(project / "big.py"))) is not None


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda p: _read(p, "small.py"), id="small file"),
        pytest.param(lambda p: _read(p, "big.py", offset=100, limit=40), id="targeted read"),
        pytest.param(lambda p: _read(p, "big.py", limit=40), id="limit only"),
        pytest.param(lambda p: _read(p, "logo.png"), id="image"),
        pytest.param(lambda p: _read(p, "blob.dat"), id="binary by content"),
        pytest.param(lambda p: _read(p, "missing.py"), id="no such file"),
        pytest.param(lambda p: _bash(p, "cat big.py | grep x"), id="piped"),
        pytest.param(lambda p: _bash(p, "cat big.py > copy.py"), id="redirected"),
        pytest.param(lambda p: _bash(p, "head big.py"), id="head, 10 lines"),
        pytest.param(lambda p: _bash(p, "tail -n 50 big.py"), id="tail, 50 lines"),
        pytest.param(lambda p: _bash(p, "python big.py"), id="not a reader"),
        pytest.param(lambda p: {"tool_name": "Edit", "tool_input": {}, "cwd": str(p)}, id="other tool"),
    ],
)
def test_targeted_small_and_other_calls_pass(project: Path, call: Any) -> None:
    assert _hook(call(project)) is None


@pytest.mark.parametrize("command", ["cat big.py", "less big.py", "head -n 2000 big.py", "tail -2000 big.py"])
def test_reading_a_big_file_whole_through_the_shell_is_refused(project: Path, command: str) -> None:
    out = _hook(_bash(project, command))
    assert out is not None and "big.py" in out["hookSpecificOutput"]["permissionDecisionReason"]


def test_delegation_off_or_a_broken_call_never_blocks(project: Path) -> None:
    assert _hook(_read(project, "big.py"), worker="") is None
    env = {"PATH": os.environ["PATH"], "CLAUDE_PLUGIN_OPTION_WORKER_MODEL": "m"}
    done = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, env=env)  # noqa: S603
    assert done.returncode == 0 and done.stdout == ""


def test_the_limit_is_the_users(project: Path) -> None:
    assert _hook(_read(project, "big.py"), min_lines="2000") is None
    assert _hook(_read(project, "small.py"), min_lines="10") is not None


# ---- odux_read against a fake gateway ----


class _Gateway:
    def __init__(self, status: int = 200, answer: str = "- `x` (line 1): set to 1") -> None:
        self.requests: list[tuple[dict[str, str], dict[str, Any]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 - the http.server name
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                outer.requests.append(({k.lower(): v for k, v in self.headers.items()}, body))
                reply = {
                    "model": body["model"],
                    "choices": [{"message": {"content": answer}}],
                    "usage": {"prompt_tokens": 900, "completion_tokens": 30},
                }
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(reply).encode())

            def log_message(self, *args: Any) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


def _ask(
    project: Path, gateway: str, *paths: str, key: str = "ia_secret_key", extra: tuple[str, ...] = ()
) -> subprocess.CompletedProcess[str]:
    env = {"PATH": os.environ["PATH"], "IA_API_KEY": key}
    argv = [
        sys.executable,
        str(READ),
        "--gateway",
        gateway,
        "--model",
        "deepseek-flash",
        "--run",
        "s-1",
        "--question",
        "What is x?",
        "--paths",
        *paths,
        *extra,
    ]
    return subprocess.run(argv, capture_output=True, text=True, env=env, cwd=project, timeout=30)  # noqa: S603 - this interpreter and the plug-in's own script


def test_it_asks_the_reading_model_through_the_gateway_with_numbered_lines(project: Path) -> None:
    gw = _Gateway()
    done = _ask(project, gw.url, "big.py", "small.py")
    gw.server.shutdown()
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "- `x` (line 1): set to 1"
    assert "2 file(s), 900 in / 30 out tokens" in done.stderr and "ia_secret_key" not in done.stderr + done.stdout
    headers, body = gw.requests[0]
    assert headers["x-api-key"] == "ia_secret_key" and headers["x-ia-agent"] == "claude-code-delegated-read"
    assert headers["x-ia-run"] == "s-1" and body["model"] == "deepseek-flash"
    prompt = body["messages"][1]["content"]
    assert '<file path="big.py">' in prompt and "  1200  x = 1" in prompt and prompt.endswith("Question: What is x?")


@pytest.mark.parametrize(
    ("make", "path", "why"),
    [
        (lambda p: None, "../outside.py", "outside the current folder"),
        (lambda p: (p / ".env").write_text("KEY=1"), ".env", "looks like a secret"),
        (lambda p: (p / ".env.local").write_text("KEY=1"), ".env.local", "looks like a secret"),
        (lambda p: (p / "server.pem").write_text("-----"), "server.pem", "looks like a secret"),
        (lambda p: None, "logo.png", "binary"),
    ],
)
def test_files_that_must_not_leave_are_refused_before_any_call(project: Path, make: Any, path: str, why: str) -> None:
    (project.parent / "outside.py").write_text("secret = 1\n")
    make(project)
    gw = _Gateway()
    done = _ask(project, gw.url, "small.py", path)
    gw.server.shutdown()
    assert done.returncode == 2 and why in done.stderr and gw.requests == []


def test_too_much_text_in_one_call_is_refused_before_any_call(project: Path) -> None:
    gw = _Gateway()
    done = _ask(project, gw.url, "small.py", "big.py", extra=("--max-chars", "1000"))
    gw.server.shutdown()
    assert done.returncode == 2 and "more than 1,000 characters" in done.stderr and gw.requests == []


def test_no_key_or_a_gateway_error_says_what_to_do_instead(project: Path) -> None:
    gw = _Gateway()
    assert "set IA_API_KEY" in _ask(project, gw.url, "small.py", key="").stderr
    gw.server.shutdown()
    bad = _Gateway(status=500)
    done = _ask(project, bad.url, "small.py")
    bad.server.shutdown()
    assert done.returncode == 1 and "HTTP 500" in done.stderr and "offset/limit" in done.stderr
    assert "http://" in _ask(project, "file:///etc/passwd", "small.py").stderr


def test_the_scripts_use_the_standard_library_only() -> None:
    # Users run them with whatever python3 their machine has, with nothing installed.
    allowed = {"__future__", "argparse", "json", "os", "shlex", "sys", "urllib", "pathlib"}
    for script in (PLUGIN / "scripts").glob("*.py"):
        for node in ast.walk(ast.parse(script.read_text())):
            if isinstance(node, ast.Import):
                names = {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names = {(node.module or "").split(".")[0]}
            else:
                continue
            assert names <= allowed, f"{script.name} imports {names - allowed}"


def test_options_can_come_from_the_environment_when_the_settings_leave_them_unset(project: Path) -> None:
    env = {"PATH": os.environ["PATH"], "ODUX_READ_MODEL": "local-reader", "ODUX_MIN_LINES": "100"}
    call = json.dumps(_read(project, "big.py"))
    done = subprocess.run(  # noqa: S603 - this interpreter and the plug-in's own script
        [sys.executable, str(HOOK)], input=call, capture_output=True, text=True, env=env, check=True
    )
    reason = json.loads(done.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    assert "--model local-reader" in reason and "over 100" in reason and "http://127.0.0.1:8787/v1" in reason
    # a value in the plug-in's settings wins over the environment
    env["CLAUDE_PLUGIN_OPTION_WORKER_MODEL"] = "from-settings"
    done = subprocess.run(  # noqa: S603
        [sys.executable, str(HOOK)], input=call, capture_output=True, text=True, env=env, check=True
    )
    assert "--model from-settings" in done.stdout
