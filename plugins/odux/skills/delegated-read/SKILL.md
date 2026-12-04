---
name: delegated-read
description: How to ask about big files with odux-read instead of reading them whole. Use when a Read or cat of a large file was refused by the odux hook, or before reading several large files just to answer a question about them.
---

# Asking about big files with odux-read

A whole read of a big file costs this session's model many tokens for little reasoning. With this plug-in on, such a
read is refused and a cheaper model reads the files for you, through the user's ODUX gateway (priced and traced).

## When

- To understand big files: what a module does, where something is defined or called, which settings exist.
- Not to edit: before changing code, read the exact lines with Read's `offset` and `limit`. The reading model's line
  numbers are usually right, but check them.
- Not for reasoning that matters: debugging a subtle fault, security or concurrency questions, design decisions. Ask
  for the relevant location, then read that part yourself.

## How

The refusal message gives the exact command; fill in the question:

```bash
python3 <plug-in folder>/scripts/odux_read.py --gateway <address> --model <reading model> --question "Which functions write to the database, and where?" --paths src/service.py src/handler.py
```

- Ask one precise question; put every file it needs in the same call.
- Follow-up questions: run it again with the same paths. The files go to the reading model, not into this session.
- The answer prints with names and line numbers; a note of the tokens used goes to stderr.

## When it fails

- `refused`: the file is outside the project, looks like a secret, or the files are too large together. Ask about
  fewer files, or read the section you need with `offset`/`limit`.
- `set IA_API_KEY`: the user's key is not in the environment; tell the user, and read the section you need meanwhile.
- The gateway did not answer: read the section you need with `offset`/`limit`.
