"""Create a project's content folder: ``brand.md`` from a template, ``media/`` and an empty ``queue.json``."""

from __future__ import annotations

from pathlib import Path

from social import models, queue_store

BRAND_TEMPLATE = """# Brand voice

(Describe how you sound. Claude reads this to write captions in your voice.)

## Voice

- Write like this: ...

## Banned words and phrases

- ...

## Hashtags

- #...

## Alt-text style

- Describe the image plainly, one or two sentences, no marketing copy.
"""


def init_content(root: Path) -> None:
    """Create the content folder at ``root`` idempotently; existing files are kept."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "media").mkdir(exist_ok=True)
    brand = root / "brand.md"
    if not brand.exists():
        brand.write_text(BRAND_TEMPLATE, encoding="utf-8")
    queue_file = root / "queue.json"
    if not queue_file.exists():
        queue_store.save(queue_file, models.Queue())
