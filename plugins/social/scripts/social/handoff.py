"""Hand a post to a human: copy the caption and open the media folder and Instagram, per operating system.

Handoff mode needs no API and no password: Claude prepares everything and the human taps Share. The commands
that actually touch the desktop (clipboard, browser, file manager) go through a small injectable ``runner`` so
tests never open anything, and ``SOCIAL_NO_OPEN`` (for automation) makes the real runner touch nothing.
"""

from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path
from typing import Callable, Optional

INSTAGRAM_URL = "https://www.instagram.com/"

# A runner takes an argv and optional stdin text, and reports whether the command succeeded.
Runner = Callable[[list[str], Optional[str]], bool]


def _run(argv: list[str], text: Optional[str] = None) -> bool:
    """Run a command, feeding ``text`` on stdin; under SOCIAL_NO_OPEN it does nothing and reports failure."""
    if os.environ.get("SOCIAL_NO_OPEN"):
        return False
    try:
        subprocess.run(
            argv,
            input=text.encode("utf-8") if text is not None else None,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def clipboard_candidates(system: str) -> list[list[str]]:
    """The clipboard commands to try, in order, for ``system`` (the value of ``platform.system()``)."""
    if system == "Darwin":
        return [["pbcopy"]]
    if system == "Windows":
        # PowerShell's Set-Clipboard keeps Unicode (accents, emoji) intact; `clip` is an ASCII-only fallback.
        return [
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "[Console]::InputEncoding=[Text.Encoding]::UTF8;$t=[Console]::In.ReadToEnd();Set-Clipboard -Value $t",
            ],
            ["clip"],
        ]
    return [["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]


def copy_to_clipboard(text: str, *, runner: Optional[Runner] = None, system: Optional[str] = None) -> Optional[str]:
    """Copy ``text`` with the first clipboard tool that works; returns the tool name, or ``None``."""
    run = runner or _run
    for argv in clipboard_candidates(system or platform.system()):
        if run(argv, text):
            return argv[0]
    return None


def open_target(target: str, *, runner: Optional[Runner] = None, system: Optional[str] = None,
                startfile: Optional[Callable[[str], None]] = None) -> bool:
    """Open a file, folder or URL with the operating system's opener."""
    sys_name = system or platform.system()
    if sys_name == "Windows":
        # os.startfile hands the path to the shell with no command line, so & | ^ < > in it (which can come
        # from queue text) cannot be interpreted. Never route a path through `cmd /c`.
        opener = startfile or getattr(os, "startfile", None)
        if opener is None:
            return False
        try:
            opener(target)
            return True
        except OSError:
            return False
    run = runner or _run
    argv = ["open", target] if sys_name == "Darwin" else ["xdg-open", target]
    return run(argv, None)


def media_folder(content_root: Path, media: list[str]) -> Optional[Path]:
    """The folder to open for handoff: the first local media file's folder, else ``<content>/media``."""
    for item in media:
        if "://" in item:
            continue
        candidate = content_root / item
        if candidate.exists():
            return candidate.parent
    fallback = content_root / "media"
    return fallback if fallback.is_dir() else None
