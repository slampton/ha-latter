"""AST checks for single-source contract limits, zero silent strict truncation, and STUDIO_REV lockstep."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Final

# Contract-owned cap constant names that must derive from PROTOCOL_LIMITS / STUDIO_LIMITS
# (or an imported contract symbol), never bare numeric literals outside protocol_specs.py.
CONTRACT_OWNED_CONST_NAMES: Final[frozenset[str]] = frozenset(
    {
        "MAX_CAMERAS",
        "MAX_REMOTES",
        "MAX_THERMOSTATS",
        "MAX_LOCKS",
        "MAX_GARAGES",
        "MAX_VACUUMS",
        "MAX_AREA_CLIMATES",
        "MAX_BROADCAST_PHRASES",
        "MAX_BROADCAST_SPEAKERS",
        "MAX_DOORBELL_REPLY_PHRASES",
        "MAX_CALENDARS",
        "MAX_CALENDAR_LOCATIONS",
        "MAX_CALENDAR_WINDOW_EVENTS",
        "MAX_LYRICS_LINES",
        "MAX_DOCK_ITEMS",
        "MAX_PINNED_ITEMS",
        "MAX_PINNED_PAGE_TITLES",
        "MAX_WORLD_CLOCKS",
        "MAX_ALARM_SLOTS",
        "MAX_SCREENSAVER_CAMERA_GRID",
        "MAX_PHOTO_POOL_IDS",
        "MAX_CUSTOM_COLORS",
        "MAX_VOLUME_OVERRIDES",
        "MAX_REMOTE_GROUPS",
        "MAX_REMOTE_GROUP_REMOTES",
        "MAX_AREA_PINNED_ENTITIES",
        "MAX_IGNORED_DEVICES",
        "MAX_BACKUP_SCANNER_OFFSETS",
        "MAX_BACKUP_AREAS",
        "MAX_BACKUP_DEVICE_GROUPS",
        "MAX_SIGNATURES_PER_AREA",
        "MAX_OFFSET_DB",
        "MIN_PIN_LEN",
        "MAX_PIN_LEN",
        "PIN_SESSION_KEY_BYTES",
        "MAX_COLLECTION_NAME_LEN",
        "MAX_PHOTO_NAME_LEN",
        "MAX_COLLECTIONS",
        "MAX_UPLOADED_PHOTOS",
        "MAX_WALLPAPER_UPLOAD_BYTES",
        "MAX_MEDIA_IMPORT_BATCH",
        "DWELL_MIN_S",
        "DWELL_MAX_S",
        "FUSION_THRESHOLD_MIN_PCT",
        "FUSION_THRESHOLD_MAX_PCT",
        "_MAX_BROADCAST_SPKS",
        "_MAX_CAM_LIST",
        "_MAX_HALF_STEP_ENTITIES",
        "_DARK_LUX_MIN",
        "_DARK_LUX_MAX",
        "_BRIGHT_LUX_MIN",
        "_BRIGHT_LUX_MAX",
        "_PERSISTED_MATCHED_ADDRESSES",
        "_DOORBELL_TEST_REPLY_MAX_LEN",
        "MAX_CONCURRENT_AUDIO_STREAMS",
        "MAX_TOTAL_STREAM_SUBSCRIBERS",
        "MAX_STREAM_SUBSCRIBERS_PER_DEVICE",
    }
)


def _is_numeric_literal(node: ast.expr | None) -> bool:
    if node is None:
        return False
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(
        node.value, bool
    ):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _is_numeric_literal(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mult, ast.Add, ast.Sub)):
        return _is_numeric_literal(node.left) and _is_numeric_literal(node.right)
    return False


def _extract_const_int(tree: ast.AST, target_name: str) -> int | None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if (
                    isinstance(tgt, ast.Name)
                    and tgt.id == target_name
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, int)
                    and not isinstance(node.value.value, bool)
                ):
                    return node.value.value
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == target_name
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, int)
            and not isinstance(node.value.value, bool)
        ):
            return node.value.value
    return None


def _check_studio_rev_lockstep(
    root: Path,
    parsed_latter_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    latter_dir = root / "custom_components" / "latter"
    contract_path = latter_dir / "studio_contract.json"
    if not contract_path.is_file():
        failures.append("[STUDIO REV LOCKSTEP] Missing studio_contract.json")
        return
    try:
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        failures.append(f"[STUDIO REV LOCKSTEP] studio_contract.json invalid JSON: {exc}")
        return
    contract_rev = contract.get("studio_contract", {}).get("studio_rev")
    const_tree = parsed_latter_trees.get("custom_components/latter/const.py")
    if const_tree is None:
        failures.append("[STUDIO REV LOCKSTEP] const.py AST unavailable")
        return
    const_rev = _extract_const_int(const_tree, "STUDIO_REV")
    if const_rev != contract_rev:
        failures.append(
            f"[STUDIO REV LOCKSTEP] const.py STUDIO_REV={const_rev!r} != "
            f"studio_contract.json studio_rev={contract_rev!r}"
        )


def _check_contract_limit_assignments(
    parsed_latter_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    for rel, tree in sorted(parsed_latter_trees.items()):
        if rel.endswith("/protocol_specs.py"):
            continue
        for node in ast.walk(tree):
            names: list[tuple[str, int, ast.expr | None]] = []
            if isinstance(node, ast.Assign):
                names.extend(
                    (tgt.id, node.lineno, node.value)
                    for tgt in node.targets
                    if isinstance(tgt, ast.Name)
                )
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.append((node.target.id, node.lineno, node.value))

            failures.extend(
                f"[CONTRACT LIMITS] {rel}:{lineno} assigns bare numeric literal to "
                f"contract-owned constant {name}; source it from PROTOCOL_LIMITS or STUDIO_LIMITS"
                for name, lineno, val_node in names
                if name in CONTRACT_OWNED_CONST_NAMES and _is_numeric_literal(val_node)
            )


def _is_collection_cap_slice(node: ast.Subscript) -> bool:
    """Return True for `out[:cap]` or `list(...)[ :cap ]` collection truncations (not string prefixing)."""
    if not isinstance(node.slice, ast.Slice):
        return False
    if node.slice.lower is not None or node.slice.step is not None or node.slice.upper is None:
        return False
    if isinstance(node.value, ast.Name) and node.value.id in {"out", "items", "cleaned", "result"}:
        return True
    return isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "list"


def _raises_settings_scope_error(fn: ast.FunctionDef) -> bool:
    for node in ast.walk(fn):
        if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
            func = node.exc.func
            if isinstance(func, ast.Name) and func.id == "SettingsScopeError":
                return True
    return False


def _has_strict_param(fn: ast.FunctionDef) -> bool:
    all_args = [*fn.args.args, *fn.args.kwonlyargs]
    return any(arg.arg == "strict" for arg in all_args)


def _check_no_silent_truncation(
    parsed_latter_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    tree = parsed_latter_trees.get("custom_components/latter/studio/settings_cleaners.py")
    if tree is None:
        failures.append("[NO SILENT TRUNCATION] studio/settings_cleaners.py AST unavailable")
        return

    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        cap_slices = [
            sub for sub in ast.walk(node) if isinstance(sub, ast.Subscript) and _is_collection_cap_slice(sub)
        ]
        if not cap_slices:
            continue
        if not _has_strict_param(node) or not _raises_settings_scope_error(node):
            failures.append(
                f"[NO SILENT TRUNCATION] studio/settings_cleaners.py:{node.lineno} "
                f"function {node.name}() slices a collection without a strict=True SettingsScopeError guard"
            )
            continue
        failures.extend(
            f"[NO SILENT TRUNCATION] studio/settings_cleaners.py:{stmt.lineno} "
            f"{node.name}() unconditionally slices on return without gating strict=True"
            for stmt in node.body
            if isinstance(stmt, ast.Return)
            and isinstance(stmt.value, ast.Subscript)
            and _is_collection_cap_slice(stmt.value)
        )


def check_contract_limits_and_cleaners(
    root: Path,
    parsed_latter_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Enforce single-source contract limits, zero silent strict truncation, and STUDIO_REV lockstep."""
    _check_studio_rev_lockstep(root, parsed_latter_trees, failures)
    _check_contract_limit_assignments(parsed_latter_trees, failures)
    _check_no_silent_truncation(parsed_latter_trees, failures)
