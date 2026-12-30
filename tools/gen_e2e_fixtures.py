#!/usr/bin/env python3
"""Regenerate golden QueryBus E2E fixtures under `frontend_src/e2e/fixtures/`.

Runs `tests/test_studio_golden_fixtures.py` against real Home Assistant Core with
`UPDATE_GOLDEN_FIXTURES=1` so committed JSON snapshots match live `QueryBus` output.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    env = dict(os.environ)
    env["UPDATE_GOLDEN_FIXTURES"] = "1"
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "tests/test_studio_golden_fixtures.py",
        "-q",
    ]
    res = subprocess.run(cmd, cwd=REPO_ROOT, env=env, check=False)  # noqa: S603
    return int(res.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
