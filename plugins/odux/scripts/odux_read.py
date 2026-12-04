#!/usr/bin/env python3
"""odux-read: ask a cheaper model about files, through your ODUX gateway, instead of reading them whole (HS7.3).

    python3 scripts/odux_read.py --gateway <address>/v1 --model <reading model> --question "..." --paths a.py

The files are sent with line numbers, so the answer can point at lines; the answer is printed, and a one-line note of
what the call used goes to stderr. The key is read from the IA_API_KEY environment variable, never from an argument
(arguments end up in shell history and in the agent's transcript). The call is marked ``x-ia-agent:
claude-code-delegated-read`` so the gateway files it as delegated reading, priced and traced like any other call.

Refused: a file outside the current folder (so nothing beyond the project is sent to a model), a file that looks
like a secret (.env, keys, credentials), a binary file, and more than ``--max-chars`` of text in all.
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

AGENT = "claude-code-delegated-read"
SECRET_NAMES = (".env", ".netrc", ".npmrc", ".pypirc", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials")
SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore")
SYSTEM = (
    "You read code and files for another engineer who will act on your answer. Answer the question only, in short "
    "bullets, no preamble. Start each bullet with the exact name (file, function, class, setting) and the line "
    "numbers shown in the files. If the files do not answer the question, say so plainly; never guess. Do not "
    "rewrite or reproduce the code unless the question asks for a specific short excerpt."
)


class Refused(Exception):
    pass


def looks_secret(path: Path) -> bool:
    name = path.name.lower()
    return name.startswith(".env") or name in SECRET_NAMES or name.endswith(SECRET_SUFFIXES)


def load(paths: list[str], root: Path, max_chars: int) -> list[tuple[str, str]]:
    """``(shown path, numbered text)`` per file; ``Refused`` naming the first file that may not be sent."""
    out, total = [], 0
    for raw in paths:
        path = (root / raw).resolve()
        if root not in path.parents and path != root:
            raise Refused(f"{raw}: outside the current folder; only files of this project are sent")
        if looks_secret(path):
            raise Refused(f"{raw}: looks like a secret (keys, .env, credentials); not sent")
        if not path.is_file():
            raise Refused(f"{raw}: not a file")
        data = path.read_bytes()
        if b"\0" in data[:8192]:
            raise Refused(f"{raw}: a binary file; not sent")
        text = data.decode("utf-8", errors="replace")
        total += len(text)
        if total > max_chars:
            raise Refused(f"more than {max_chars:,} characters in all; ask about fewer files at once")
        numbered = "\n".join(f"{i:>6}  {line}" for i, line in enumerate(text.splitlines(), 1))
        out.append((path.relative_to(root).as_posix(), numbered))
    return out


def ask(gateway: str, model: str, key: str, run: str, question: str, files: list[tuple[str, str]]) -> dict:
    blocks = "\n\n".join(f'<file path="{p}">\n{t}\n</file>' for p, t in files)
    body = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"{blocks}\n\nQuestion: {question}"},
        ],
    }
    headers = {"content-type": "application/json", "x-api-key": key, "x-ia-agent": AGENT}
    if run:
        headers["x-ia-run"] = run
    if not gateway.startswith(("http://", "https://")):
        raise Refused(f"{gateway}: the gateway address must start with http:// or https://")
    url = gateway.rstrip("/") + "/chat/completions"
    req = urllib.request.Request(url, json.dumps(body).encode(), headers)  # noqa: S310 - http(s) checked above
    with urllib.request.urlopen(req, timeout=300) as resp:  # noqa: S310 - http(s) checked above
        return json.loads(resp.read())


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="odux_read.py", description="Ask a cheaper model about files, through ODUX.")
    p.add_argument("--gateway", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--question", required=True)
    p.add_argument("--paths", nargs="+", required=True)
    p.add_argument("--run", default="")
    p.add_argument("--max-chars", type=int, default=400_000)
    a = p.parse_args(argv)
    key = os.environ.get("IA_API_KEY", "")
    if not key:
        print("odux-read: set IA_API_KEY (your ODUX key) in the environment Claude Code starts from", file=sys.stderr)
        return 2
    try:
        files = load(a.paths, Path.cwd().resolve(), a.max_chars)
        reply = ask(a.gateway, a.model, key, a.run, a.question, files)
    except Refused as exc:
        print(f"odux-read: refused: {exc}", file=sys.stderr)
        return 2
    except urllib.error.HTTPError as exc:
        print(
            f"odux-read: the gateway answered HTTP {exc.code}; read the section you need with offset/limit instead",
            file=sys.stderr,
        )
        return 1
    except (urllib.error.URLError, OSError, ValueError) as exc:
        print(
            f"odux-read: could not reach the gateway ({type(exc).__name__}); read the section you need instead",
            file=sys.stderr,
        )
        return 1
    answer = ((reply.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    usage = reply.get("usage") or {}
    print(answer.strip() or "(the reading model gave no answer)")
    print(
        f"[odux-read] {reply.get('model') or a.model}: {len(files)} file(s), {usage.get('prompt_tokens', '?')} in / "
        f"{usage.get('completion_tokens', '?')} out tokens; line numbers are the reading model's, check before editing",
        file=sys.stderr,
    )
    return 0 if answer.strip() else 1


if __name__ == "__main__":
    raise SystemExit(main())
