"""Pure-stdlib repository path, firmware core revision, and Node ESM test helpers."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any, Final

REPO_ROOT: Final[Path] = Path(__file__).resolve().parent.parent.parent
LATTER_DIR: Final[Path] = REPO_ROOT / "custom_components" / "latter"
FRONTEND_DIR: Final[Path] = REPO_ROOT / "frontend_src"
FRONTEND_SRC: Final[Path] = FRONTEND_DIR / "src"
NODE_BIN: Final[str | None] = shutil.which("node")
_CORE_REV_FALLBACK: Final[int] = 2026123008


def _resolve_test_core_rev() -> int:
    """Resolve `LATTER_CORE_REV` dynamically from `esphome-latter-core` when present."""
    hal_manifest = (
        REPO_ROOT.parent / "esphome-latter-core" / "include" / "hal_manifest.h"
    )
    if hal_manifest.is_file():
        match = re.search(
            r"^\s*#define\s+LATTER_CORE_REV\s+(\d+)L?\b",
            hal_manifest.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        if match is not None:
            return int(match.group(1))
    return _CORE_REV_FALLBACK


TEST_CORE_REV: Final[int] = _resolve_test_core_rev()


def run_studio_node_esm(module_js: str) -> Any:
    """Execute a pure ESM snippet against TypeScript Studio modules via `node-ts-loader.mjs`."""
    if not NODE_BIN:
        raise RuntimeError("node is not installed")
    out = subprocess.run(  # noqa: S603
        [
            NODE_BIN,
            "--no-warnings",
            "--import",
            "./src/lib/node-ts-loader.mjs",
            "--input-type=module",
            "-",
        ],
        cwd=FRONTEND_DIR,
        input=module_js,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if out.returncode != 0:
        raise RuntimeError(
            f"Node ESM execution failed ({out.returncode}):\n{out.stderr}\n{out.stdout}"
        )
    return json.loads(out.stdout)
