# ODUX plug-in for Claude Code

Sends a whole read of a big file to a cheaper model, through your ODUX gateway. The model you pay most for reads only
the lines it edits.

## How it works

- **A hook (`PreToolUse`)** refuses a whole read of a text file longer than the limit (350 lines by default). That
  covers Claude's Read tool with no `offset` or `limit`, and a plain `cat`, `less` or `more`. It also covers a `head` or
  `tail` asking for more lines than the limit. The refusal tells Claude the exact command to run instead.
  - **What still passes:** targeted reads, and anything piped, chained or redirected.
  - **If something goes wrong:** with no reading model set, or if anything in the hook fails, it lets the read through.
    It never stops Claude working.
- **`scripts/odux_read.py`** sends the files, with line numbers, and Claude's question to the reading model through your gateway.
  It prints the answer.
  - **What it won't send:** files outside the current folder, files that look like secrets (`.env`, keys,
    credentials), binary files, and more than 400,000 characters in one call.
  - **How it shows up:** the call is marked as agent `claude-code-delegated-read`, so ODUX files, prices and traces it
    like any other call.
- **A skill (`delegated-read`)** tells Claude when to ask and when to read the lines itself. It reads the lines itself
  before editing, and for debugging, security and design questions.

## Setup

```bash
claude plugin marketplace add smoolzone/odux-plugins
claude plugin install odux@odux
```

1. After installing, run `/plugin configure odux@odux` in Claude Code and set **Model that reads for Claude** (any model your gateway serves, including a local
   one). Leave it empty to turn delegation off.
2. Put your ODUX key in `IA_API_KEY`, in the environment Claude Code starts from (for example your shell profile).
   It is never passed as an argument, so it stays out of shell history and Claude's transcript.
3. Check **Gateway address** (default `http://127.0.0.1:8787/v1`).

For scripted runs (CI, a test harness), the options can also come from `ODUX_READ_MODEL`, `ODUX_GATEWAY_URL` and
`ODUX_MIN_LINES` in the environment Claude Code starts from; a value set in the plug-in's settings wins.

Needs `python3` on the machine. Both scripts use only the standard library.

## What it does not do

- **Edits:** Claude still reads the lines it changes.
- **Reasoning:** a cheaper model misses subtle faults, so the skill keeps those questions with Claude.
- **Code writing:** not delegated. Code a model writes should not reach disk unseen.

Whether delegation saves money without costing finished work is measured, not assumed. ODUX's job harness runs the
same jobs with and without it. Until ODUX's holdback comparison measures it, any saving is a projection.
