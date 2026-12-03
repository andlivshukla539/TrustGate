"""Where the gate writes runtime artifacts (logs, benchmark caches).

In a checkout these belong next to ``main.py`` (``apps/api/``), where
``.gitignore`` already expects them. An installed copy must not write into
``site-packages``, so it falls back to the working directory; either can be
overridden with ``TRUSTGATE_DATA_DIR``.
"""
from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    override = os.getenv("TRUSTGATE_DATA_DIR")
    if override:
        return Path(override).expanduser()
    checkout = Path(__file__).resolve().parent.parent
    return checkout if (checkout / "requirements.txt").exists() else Path.cwd()
