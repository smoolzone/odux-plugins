"""Handoff helpers: clipboard and opener command selection per OS, and the media folder."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from social import handoff


class FakeRunner:
    """Records the argv it is asked to run; ``succeed=None`` runs everything, else only the named tools."""

    def __init__(self, succeed: Optional[set[str]] = None) -> None:
        self.calls: list[tuple[list[str], Optional[str]]] = []
        self.succeed = succeed

    def __call__(self, argv: list[str], text: Optional[str] = None) -> bool:
        self.calls.append((argv, text))
        return self.succeed is None or argv[0] in self.succeed


def test_clipboard_uses_pbcopy_on_macos() -> None:
    runner = FakeRunner(succeed={"pbcopy"})
    assert handoff.copy_to_clipboard("hi", runner=runner, system="Darwin") == "pbcopy"
    assert runner.calls == [(["pbcopy"], "hi")]


def test_windows_clipboard_uses_powershell_set_clipboard_via_stdin() -> None:
    runner = FakeRunner()  # everything succeeds; the first candidate wins
    method = handoff.copy_to_clipboard("héllo 👋", runner=runner, system="Windows")
    assert method == "powershell"
    argv, text = runner.calls[0]
    assert argv[0] == "powershell" and "Set-Clipboard" in " ".join(argv)
    assert text == "héllo 👋"  # the caption goes on stdin, keeping Unicode intact
    assert "héllo" not in " ".join(argv)  # never on the command line


def test_windows_clipboard_falls_back_to_clip() -> None:
    runner = FakeRunner(succeed={"clip"})  # powershell fails, clip works
    assert handoff.copy_to_clipboard("hi", runner=runner, system="Windows") == "clip"


def test_clipboard_tries_linux_tools_in_order() -> None:
    runner = FakeRunner(succeed={"xclip"})  # wl-copy fails, xclip works
    assert handoff.copy_to_clipboard("hi", runner=runner, system="Linux") == "xclip"
    assert [argv[0] for argv, _ in runner.calls] == ["wl-copy", "xclip"]


def test_no_clipboard_tool_returns_none() -> None:
    runner = FakeRunner(succeed=set())
    assert handoff.copy_to_clipboard("hi", runner=runner, system="Darwin") is None
    assert [argv[0] for argv, _ in runner.calls] == ["pbcopy"]


def test_open_target_uses_the_os_opener() -> None:
    cases = [("Darwin", ["open", "x"]), ("Linux", ["xdg-open", "x"])]
    for system, expected in cases:
        runner = FakeRunner()
        assert handoff.open_target("x", runner=runner, system=system) is True
        assert runner.calls == [(expected, None)]


def test_windows_open_never_uses_cmd() -> None:
    opened: list[str] = []
    runner = FakeRunner()
    ok = handoff.open_target("a & b", system="Windows", runner=runner, startfile=opened.append)
    assert ok is True
    assert opened == ["a & b"]  # handed to os.startfile directly,
    assert runner.calls == []  # never through a shell (cmd would eat the "&")


def test_media_folder_prefers_a_local_media_files_folder(tmp_path: Path) -> None:
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "a.jpg").write_bytes(b"x")
    assert handoff.media_folder(tmp_path, ["media/a.jpg"]) == tmp_path / "media"


def test_media_folder_falls_back_to_the_media_dir(tmp_path: Path) -> None:
    assert handoff.media_folder(tmp_path, ["https://example.com/a.jpg"]) is None  # no media/ dir
    (tmp_path / "media").mkdir()
    assert handoff.media_folder(tmp_path, ["https://example.com/a.jpg"]) == tmp_path / "media"


def test_media_folder_is_none_without_anything(tmp_path: Path) -> None:
    assert handoff.media_folder(tmp_path, ["missing.jpg"]) is None
