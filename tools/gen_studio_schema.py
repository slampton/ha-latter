#!/usr/bin/env python3
"""Generate frontend_src/src/protocol-schema.ts from protocol_v1.json + studio_contract.json."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
import json
from pathlib import Path
import sys
from typing import Any, Final

_REQUIRED_STUDIO_TOP_KEYS: Final[frozenset[str]] = frozenset(
    {
        "studio_contract",
        "limits",
        "ha_services",
        "catalog_ui",
        "shortcut_domain_actions",
        "world_clock_zones",
        "world_clock_aliases",
        "device_pref_ui",
        "group_archetypes",
    }
)
_STUDIO_ONLY_TOP_KEYS: Final[frozenset[str]] = _REQUIRED_STUDIO_TOP_KEYS - {"limits"}
_UNUSED_TS_DEFAULTS: Final[frozenset[str]] = frozenset({"activity_card"})
_REQUIRED_PREF_UI_KEYS: Final[frozenset[str]] = frozenset(
    {"label", "section", "group_tier", "unit"}
)
_OPTIONAL_PREF_UI_KEYS: Final[frozenset[str]] = frozenset(
    {"min_protocol_rev", "required_cap"}
)
_ALLOWED_ARCHETYPE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "is_round",
        "has_imu",
        "has_battery",
        "has_ble_beacon",
        "is_roaming_device",
        "hw_jpeg",
        "default_hw_jpeg",
        "grid_cols",
        "grid_rows",
    }
)
_VALID_GROUP_TIERS: Final[frozenset[str | None]] = frozenset(
    {"behavior", "display", "interface", None}
)
_CSV_DEFAULT_KEYS: Final[frozenset[str]] = frozenset(
    {
        "dock_routes",
        "activity_sources",
        "area_categories",
        "home_categories",
        "tools_items",
        "games_items",
    }
)


def _ts_json(val: Any) -> str:
    return json.dumps(val, ensure_ascii=False)


def _validate_pref_ui_coverage(
    device_pref_specs: list[dict[str, Any]],
    device_pref_ui: dict[str, Any],
    protocol_caps: Mapping[str, Any] | None = None,
) -> None:
    if not isinstance(device_pref_specs, list) or not device_pref_specs:
        raise ValueError("protocol_v1.json['device_pref_specs'] must be a non-empty list")
    if not isinstance(device_pref_ui, dict) or not device_pref_ui:
        raise ValueError("studio_contract.json['device_pref_ui'] must be a non-empty object")

    spec_keys: list[str] = []
    seen: set[str] = set()
    for spec in device_pref_specs:
        key = str(spec.get("key") or "")
        if not key:
            raise ValueError("protocol_v1.json['device_pref_specs'] contains an entry with empty key")
        if key in seen:
            raise ValueError(f"Duplicate key {key!r} in protocol_v1.json['device_pref_specs']")
        seen.add(key)
        spec_keys.append(key)

    ui_key_set = set(device_pref_ui.keys())
    missing_ui = sorted(seen - ui_key_set)
    extra_ui = sorted(ui_key_set - seen)
    if missing_ui or extra_ui:
        raise ValueError(
            "1:1 key coverage mismatch between protocol_v1.json['device_pref_specs'] and "
            f"studio_contract.json['device_pref_ui'] (missing={missing_ui}, extra={extra_ui})"
        )

    valid_caps = set(protocol_caps.keys()) if isinstance(protocol_caps, dict) else set()
    for key in spec_keys:
        ui = device_pref_ui[key]
        if not isinstance(ui, dict):
            raise ValueError(f"studio_contract.json['device_pref_ui'][{key!r}] must be an object")
        ui_fields = set(ui.keys())
        missing_f = sorted(_REQUIRED_PREF_UI_KEYS - ui_fields)
        extra_f = sorted(ui_fields - (_REQUIRED_PREF_UI_KEYS | _OPTIONAL_PREF_UI_KEYS))
        if missing_f or extra_f:
            raise ValueError(
                f"studio_contract.json['device_pref_ui'][{key!r}] field mismatch "
                f"(missing={missing_f}, extra={extra_f})"
            )
        if not isinstance(ui["label"], str) or not ui["label"].strip():
            raise ValueError(f"device_pref_ui[{key!r}].label must be a non-empty string")
        if not isinstance(ui["section"], str) or not ui["section"].strip():
            raise ValueError(f"device_pref_ui[{key!r}].section must be a non-empty string")
        if ui["group_tier"] not in _VALID_GROUP_TIERS:
            raise ValueError(
                f"device_pref_ui[{key!r}].group_tier {ui['group_tier']!r} must be one of "
                "('behavior', 'display', 'interface', None)"
            )
        if not isinstance(ui["unit"], str):
            raise ValueError(f"device_pref_ui[{key!r}].unit must be a string")
        if "min_protocol_rev" in ui:
            mrev = ui["min_protocol_rev"]
            if isinstance(mrev, bool) or not isinstance(mrev, int) or mrev < 1:
                raise ValueError(f"device_pref_ui[{key!r}].min_protocol_rev must be int >= 1")
        if "required_cap" in ui:
            rcap = ui["required_cap"]
            if not isinstance(rcap, str) or (valid_caps and rcap not in valid_caps):
                raise ValueError(
                    f"device_pref_ui[{key!r}].required_cap {rcap!r} not in protocol capabilities"
                )


def _validate_group_archetypes(group_archetypes: Any) -> None:
    if not isinstance(group_archetypes, dict) or not group_archetypes:
        raise ValueError("studio_contract.json['group_archetypes'] must be a non-empty object")
    for arch_id, spec in group_archetypes.items():
        if not isinstance(arch_id, str) or not arch_id.strip():
            raise ValueError("studio_contract.json['group_archetypes'] contains an empty key")
        if not isinstance(spec, dict):
            raise ValueError(f"group_archetypes[{arch_id!r}] must be an object")
        extra = sorted(set(spec.keys()) - _ALLOWED_ARCHETYPE_KEYS)
        if extra:
            raise ValueError(f"group_archetypes[{arch_id!r}] has unknown keys: {extra}")


def _validate_catalog_ui_coverage(
    protocol_catalogs: dict[str, Any],
    catalog_ui: dict[str, Any],
) -> None:
    if not isinstance(protocol_catalogs, dict) or "shortcut_routes" not in protocol_catalogs:
        raise ValueError("protocol_v1.json['catalogs'] must be an object containing 'shortcut_routes'")
    if not isinstance(catalog_ui, dict):
        raise ValueError("studio_contract.json['catalog_ui'] must be an object")

    route_groups = catalog_ui.get("shortcut_route_groups")
    if not isinstance(route_groups, dict):
        raise ValueError("studio_contract.json['catalog_ui']['shortcut_route_groups'] must be an object")
    route_tokens = {str(r["token"]) for r in protocol_catalogs["shortcut_routes"]}
    if set(route_groups.keys()) != route_tokens:
        missing = sorted(route_tokens - set(route_groups.keys()))
        extra = sorted(set(route_groups.keys()) - route_tokens)
        raise ValueError(
            "1:1 key mismatch between protocol_v1.json['catalogs']['shortcut_routes'] and "
            f"studio_contract.json['catalog_ui']['shortcut_route_groups'] (missing={missing}, extra={extra})"
        )
    for tok, grp in route_groups.items():
        if not isinstance(grp, str) or not grp.strip():
            raise ValueError(f"catalog_ui.shortcut_route_groups[{tok!r}] must be a non-empty string")

    catalog_labels = catalog_ui.get("catalog_labels")
    if not isinstance(catalog_labels, dict):
        raise ValueError("studio_contract.json['catalog_ui']['catalog_labels'] must be an object")
    non_fw_cats = set(protocol_catalogs.keys()) - {"shortcut_routes"}
    if set(catalog_labels.keys()) != non_fw_cats:
        missing_c = sorted(non_fw_cats - set(catalog_labels.keys()))
        extra_c = sorted(set(catalog_labels.keys()) - non_fw_cats)
        raise ValueError(
            "1:1 catalog mismatch between protocol_v1.json['catalogs'] and "
            f"studio_contract.json['catalog_ui']['catalog_labels'] (missing={missing_c}, extra={extra_c})"
        )
    for cat_name in sorted(non_fw_cats):
        labels_map = catalog_labels[cat_name]
        if not isinstance(labels_map, dict):
            raise ValueError(f"catalog_ui.catalog_labels[{cat_name!r}] must be an object")
        cat_tokens = {str(item["token"]) for item in protocol_catalogs[cat_name]}
        if set(labels_map.keys()) != cat_tokens:
            missing_t = sorted(cat_tokens - set(labels_map.keys()))
            extra_t = sorted(set(labels_map.keys()) - cat_tokens)
            raise ValueError(
                f"1:1 token mismatch for catalog {cat_name!r} "
                f"(missing={missing_t}, extra={extra_t})"
            )
        for tok, lbl in labels_map.items():
            if not isinstance(lbl, str) or not lbl.strip():
                raise ValueError(f"catalog_ui.catalog_labels[{cat_name!r}][{tok!r}] must be a non-empty string")


def _validate_shortcut_domain_actions(shortcut_domain_actions: Any) -> None:
    if not isinstance(shortcut_domain_actions, dict) or not shortcut_domain_actions:
        raise ValueError("studio_contract.json['shortcut_domain_actions'] must be a non-empty object")
    for dom, acts in shortcut_domain_actions.items():
        if not isinstance(dom, str) or not dom.strip():
            raise ValueError("studio_contract.json['shortcut_domain_actions'] contains an empty domain key")
        if (
            not isinstance(acts, list)
            or not acts
            or not all(isinstance(a, str) and bool(a.strip()) for a in acts)
        ):
            raise ValueError(
                f"studio_contract.json['shortcut_domain_actions'][{dom!r}] must be a non-empty string list"
            )
        if len(set(acts)) != len(acts):
            raise ValueError(
                f"studio_contract.json['shortcut_domain_actions'][{dom!r}] contains duplicate actions"
            )


def _validate_limits_parity(
    protocol_limits: Any,
    studio_limits: Any,
) -> None:
    if not isinstance(protocol_limits, dict) or not protocol_limits:
        raise ValueError("protocol_v1.json['limits'] must be a non-empty object")
    if not isinstance(studio_limits, dict) or not studio_limits:
        raise ValueError("studio_contract.json['limits'] must be a non-empty object")
    overlap = sorted(set(protocol_limits.keys()) & set(studio_limits.keys()))
    if overlap:
        raise ValueError(
            f"Duplicate limit keys across protocol_v1.json and studio_contract.json: {overlap}"
        )
    for k, v in studio_limits.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"studio_contract.json['limits'][{k!r}] must be numeric, got {v!r}")
    checks: tuple[tuple[bool, str], ...] = (
        (
            studio_limits["remote_group_remotes_max"] <= protocol_limits["remotes_max_records"],
            "remote_group_remotes_max must be <= protocol limits.remotes_max_records",
        ),
        (
            studio_limits["system_cameras_max"] >= protocol_limits["cameras_max_records"],
            "system_cameras_max must be >= protocol limits.cameras_max_records",
        ),
        (
            studio_limits["system_remotes_max"] >= protocol_limits["remotes_max_records"],
            "system_remotes_max must be >= protocol limits.remotes_max_records",
        ),
        (
            studio_limits["photo_pool_ids_max"] <= studio_limits["photo_library_max"],
            "photo_pool_ids_max must be <= photo_library_max",
        ),
        (
            studio_limits["announce_title_max_len"] <= protocol_limits["notify_title_max_bytes"],
            "announce_title_max_len must be <= protocol limits.notify_title_max_bytes",
        ),
        (
            studio_limits["doorbell_test_reply_max_len"] <= protocol_limits["notify_message_max_bytes"],
            "doorbell_test_reply_max_len must be <= protocol limits.notify_message_max_bytes",
        ),
        (
            studio_limits["ble_ref_power_min_dbm"] < studio_limits["ble_ref_power_max_dbm"],
            "ble_ref_power_min_dbm must be < ble_ref_power_max_dbm",
        ),
        (
            studio_limits["ble_attenuation_min"] < studio_limits["ble_attenuation_max"],
            "ble_attenuation_min must be < ble_attenuation_max",
        ),
        (
            studio_limits["ble_max_radius_min_m"] < studio_limits["ble_max_radius_max_m"],
            "ble_max_radius_min_m must be < ble_max_radius_max_m",
        ),
        (
            studio_limits["ble_max_velocity_min_mps"] < studio_limits["ble_max_velocity_max_mps"],
            "ble_max_velocity_min_mps must be < ble_max_velocity_max_mps",
        ),
        (
            studio_limits["ble_away_timeout_min_s"] < studio_limits["ble_away_timeout_max_s"],
            "ble_away_timeout_min_s must be < ble_away_timeout_max_s",
        ),
        (
            studio_limits["area_follow_dwell_min_s"] < studio_limits["area_follow_dwell_max_s"],
            "area_follow_dwell_min_s must be < area_follow_dwell_max_s",
        ),
        (
            studio_limits["fusion_threshold_min_pct"] < studio_limits["fusion_threshold_max_pct"],
            "fusion_threshold_min_pct must be < fusion_threshold_max_pct",
        ),
        (
            studio_limits["illuminance_dark_lux_min"] < studio_limits["illuminance_dark_lux_max"],
            "illuminance_dark_lux_min must be < illuminance_dark_lux_max",
        ),
        (
            studio_limits["illuminance_bright_lux_min"] < studio_limits["illuminance_bright_lux_max"],
            "illuminance_bright_lux_min must be < illuminance_bright_lux_max",
        ),
        (
            studio_limits["camera_stream_subscribers_per_device_max"]
            <= studio_limits["camera_stream_subscribers_max"],
            "camera_stream_subscribers_per_device_max must be <= camera_stream_subscribers_max",
        ),
    )
    for ok, msg in checks:
        if not ok:
            raise ValueError(f"Cross-contract limit check failed: {msg}")


_REQUIRED_COMMAND_POLICY_KEYS: Final[frozenset[str]] = frozenset(
    {
        "scope",
        "domain",
        "min_role",
        "privacy_scope",
        "requires_rev",
        "audit",
        "mcp_exposed",
        "read_only",
    }
)
_VALID_POLICY_DOMAINS: Final[frozenset[str]] = frozenset(
    {"system", "devices", "groups", "presence", "photos", "security", "intercom", "backup"}
)
_VALID_POLICY_ROLES: Final[frozenset[str]] = frozenset({"admin", "operator", "viewer"})
_VALID_PRIVACY_SCOPES: Final[frozenset[str]] = frozenset(
    {"standard", "perimeter_checked", "sensitive_admin"}
)


def _validate_command_policies(studio_contract: dict[str, Any]) -> None:
    policies = studio_contract.get("command_policies")
    if not isinstance(policies, dict) or not policies:
        raise ValueError("studio_contract.json['studio_contract']['command_policies'] must be a non-empty object")
    sys_set = set(studio_contract["system_commands"])
    dev_set = set(studio_contract["device_commands"])
    lifecycle_set = set(studio_contract.get("lifecycle_commands", ()))
    expected = sys_set | dev_set | lifecycle_set
    if set(policies.keys()) != expected:
        missing = sorted(expected - set(policies.keys()))
        extra = sorted(set(policies.keys()) - expected)
        raise ValueError(
            "1:1 mismatch between command_policies and system/device/lifecycle commands "
            f"(missing={missing}, extra={extra})"
        )
    admin_only = set(studio_contract["admin_ui_only_commands"])
    for cmd, pol in policies.items():
        if not isinstance(pol, dict) or set(pol.keys()) != _REQUIRED_COMMAND_POLICY_KEYS:
            raise ValueError(f"command_policies[{cmd!r}] must declare exact keys {sorted(_REQUIRED_COMMAND_POLICY_KEYS)}")
        if pol["scope"] not in ("system", "device"):
            raise ValueError(f"command_policies[{cmd!r}].scope invalid: {pol['scope']!r}")
        if cmd in sys_set and pol["scope"] != "system":
            raise ValueError(f"command_policies[{cmd!r}] must have scope='system'")
        if cmd in dev_set and pol["scope"] != "device":
            raise ValueError(f"command_policies[{cmd!r}] must have scope='device'")
        if pol["domain"] not in _VALID_POLICY_DOMAINS:
            raise ValueError(f"command_policies[{cmd!r}].domain invalid: {pol['domain']!r}")
        if pol["min_role"] not in _VALID_POLICY_ROLES:
            raise ValueError(f"command_policies[{cmd!r}].min_role invalid: {pol['min_role']!r}")
        if pol["privacy_scope"] not in _VALID_PRIVACY_SCOPES:
            raise ValueError(f"command_policies[{cmd!r}].privacy_scope invalid: {pol['privacy_scope']!r}")
        for bkey in ("requires_rev", "audit", "mcp_exposed", "read_only"):
            if not isinstance(pol[bkey], bool):
                raise ValueError(f"command_policies[{cmd!r}].{bkey} must be bool")
        if cmd in admin_only and (pol["privacy_scope"] != "sensitive_admin" or pol["mcp_exposed"]):
            raise ValueError(f"command_policies[{cmd!r}] is in admin_ui_only_commands so must have privacy_scope='sensitive_admin' and mcp_exposed=false")


def validate_contracts(
    protocol_schema: dict[str, Any],
    studio_data: dict[str, Any],
) -> None:
    """Validate protocol_v1.json + studio_contract.json ownership split, limits parity, and 1:1 UI coverage."""
    leaked_keys = sorted(_STUDIO_ONLY_TOP_KEYS.intersection(protocol_schema.keys()))
    if leaked_keys:
        raise ValueError(
            f"protocol_v1.json must not contain Studio/HA-owned keys {leaked_keys}"
        )

    studio_top = set(studio_data.keys())
    if not _REQUIRED_STUDIO_TOP_KEYS.issubset(studio_top):
        missing = sorted(_REQUIRED_STUDIO_TOP_KEYS - studio_top)
        raise ValueError(f"studio_contract.json missing required top-level keys: {missing}")

    _validate_limits_parity(protocol_schema.get("limits"), studio_data.get("limits"))

    studio_contract = studio_data["studio_contract"]
    if not isinstance(studio_contract, dict) or not isinstance(studio_contract.get("studio_rev"), int):
        raise ValueError("studio_contract.json['studio_contract']['studio_rev'] must be an integer")
    for list_key in (
        "allowed_device_actions",
        "system_commands",
        "device_commands",
        "lifecycle_commands",
        "admin_ui_only_commands",
        "group_drift_exempt_keys",
    ):
        vals = studio_contract.get(list_key)
        if not isinstance(vals, list) or not vals or not all(isinstance(v, str) and v for v in vals):
            raise ValueError(f"studio_contract.json['studio_contract'][{list_key!r}] must be a non-empty string list")
    all_cmds = set(studio_contract["system_commands"]) | set(studio_contract["device_commands"])
    admin_only = studio_contract["admin_ui_only_commands"]
    if len(set(admin_only)) != len(admin_only):
        raise ValueError("studio_contract.json['studio_contract']['admin_ui_only_commands'] contains duplicates")
    unknown_admin_only = sorted(set(admin_only) - all_cmds)
    if unknown_admin_only:
        raise ValueError(
            "studio_contract.json['studio_contract']['admin_ui_only_commands'] contains unknown commands: "
            f"{unknown_admin_only}"
        )

    _validate_command_policies(studio_contract)
    if not isinstance(studio_data["ha_services"], dict) or not studio_data["ha_services"]:
        raise ValueError("studio_contract.json['ha_services'] must be a non-empty object")
    if not isinstance(studio_data["world_clock_zones"], list) or not studio_data["world_clock_zones"]:
        raise ValueError("studio_contract.json['world_clock_zones'] must be a non-empty list")
    if not isinstance(studio_data["world_clock_aliases"], list):
        raise ValueError("studio_contract.json['world_clock_aliases'] must be a list")

    _validate_catalog_ui_coverage(
        protocol_schema.get("catalogs", {}),
        studio_data["catalog_ui"],
    )
    _validate_shortcut_domain_actions(studio_data["shortcut_domain_actions"])
    _validate_group_archetypes(studio_data["group_archetypes"])
    _validate_pref_ui_coverage(
        protocol_schema.get("device_pref_specs", []),
        studio_data["device_pref_ui"],
        protocol_schema.get("capabilities"),
    )


def _append_catalogs_ts(
    lines: list[str],
    catalogs: dict[str, Any],
    catalog_ui: dict[str, Any],
) -> None:
    lines.extend(
        [
            "export interface CatalogItem {",
            "  token: string;",
            "  label: string;",
            "  group?: string;",
            "  dockOnly?: boolean;",
            "  capability?: string;",
            "}",
            "",
        ]
    )
    route_groups: dict[str, str] = catalog_ui["shortcut_route_groups"]
    catalog_labels: dict[str, dict[str, str]] = catalog_ui["catalog_labels"]

    for cat_name, cat_items in catalogs.items():
        const_name = f"{cat_name.upper()}_CATALOG"
        lines.append(f"export const {const_name}: ReadonlyArray<CatalogItem> = [")
        for item in cat_items:
            tok = str(item["token"])
            label = (
                str(item["label"])
                if cat_name == "shortcut_routes"
                else str(catalog_labels[cat_name][tok])
            )
            group = route_groups[tok] if cat_name == "shortcut_routes" else ""
            extras: list[str] = []
            if group:
                extras.append(f"group: {_ts_json(group)}")
            if item.get("dock_only"):
                extras.append("dockOnly: true")
            if item.get("capability"):
                extras.append(f"capability: {_ts_json(item['capability'])}")
            extra_str = (", " + ", ".join(extras)) if extras else ""
            lines.append(
                f"  {{token: {_ts_json(tok)}, label: {_ts_json(label)}{extra_str}}},"
            )
        lines.extend(["];", ""])


def _append_shortcut_domain_actions_ts(
    lines: list[str],
    shortcut_domain_actions: dict[str, list[str]],
) -> None:
    lines.append(
        "export const SHORTCUT_DOMAIN_ACTIONS: Readonly<Record<string, ReadonlyArray<string>>> = {"
    )
    for dom, acts in shortcut_domain_actions.items():
        acts_ts = "[" + ", ".join(_ts_json(str(a)) for a in acts) + "]"
        lines.append(f"  {_ts_json(str(dom))}: {acts_ts},")
    lines.extend(["};", ""])


def _append_world_clocks_ts(lines: list[str], world_clock_zones: list[dict[str, Any]]) -> None:
    lines.extend(
        [
            "export interface WorldClockZoneItem {",
            "  iana: string;",
            "  label: string;",
            "}",
            "",
            "export const WORLD_CLOCK_ZONES_CATALOG: ReadonlyArray<WorldClockZoneItem> = [",
        ]
    )
    lines.extend(
        f"  {{iana: {_ts_json(z['iana'])}, label: {_ts_json(z['label'])}}},"
        for z in world_clock_zones
    )
    lines.extend(["];", ""])


def _append_group_archetypes_ts(
    lines: list[str],
    group_archetypes: dict[str, dict[str, Any]],
) -> None:
    lines.extend(
        [
            "export interface GroupArchetypeCapabilitySpec {",
            "  readonly is_round?: boolean | null;",
            "  readonly has_imu?: boolean | null;",
            "  readonly has_battery?: boolean | null;",
            "  readonly has_ble_beacon?: boolean | null;",
            "  readonly is_roaming_device?: boolean | null;",
            "  readonly hw_jpeg?: boolean | null;",
            "  readonly default_hw_jpeg?: boolean;",
            "  readonly grid_cols?: number;",
            "  readonly grid_rows?: number;",
            "}",
            "",
            "export const GROUP_ARCHETYPE_CAPABILITIES: Readonly<Record<string, GroupArchetypeCapabilitySpec>> = {",
        ]
    )
    for arch_id, spec in group_archetypes.items():
        lines.append(f"  {_ts_json(arch_id)}: {_ts_json(spec)},")
    lines.extend(["};", ""])


def _append_device_pref_specs_ts(
    lines: list[str],
    device_pref_specs: list[dict[str, Any]],
    device_pref_ui: dict[str, dict[str, Any]],
) -> None:
    lines.extend(
        [
            "export interface DevicePrefSpecItem {",
            "  key: string;",
            "  label: string;",
            '  domain: "select" | "switch" | "number" | "text";',
            "  default: boolean | number | string;",
            "  section: string;",
            '  group_tier: "behavior" | "display" | "interface" | null;',
            "  options: ReadonlyArray<string>;",
            "  min: number | null;",
            "  max: number | null;",
            "  step: number | null;",
            "  unit: string;",
            "  capability: string;",
            "  min_protocol_rev?: number;",
            "  required_cap?: string;",
            "}",
            "",
            "export const DEVICE_PREF_SPECS_CATALOG: ReadonlyArray<DevicePrefSpecItem> = [",
        ]
    )
    for p in device_pref_specs:
        key = str(p["key"])
        ui = device_pref_ui[key]
        opts_ts = "[" + ", ".join(_ts_json(o) for o in (p.get("options") or [])) + "]"
        extras: list[str] = []
        if "min_protocol_rev" in ui:
            extras.append(f"min_protocol_rev: {int(ui['min_protocol_rev'])}")
        if "required_cap" in ui:
            extras.append(f"required_cap: {_ts_json(str(ui['required_cap']))}")
        extra_str = (", " + ", ".join(extras)) if extras else ""
        lines.append(
            f"  {{key: {_ts_json(key)}, label: {_ts_json(ui['label'])}, domain: {_ts_json(p['domain'])}, "
            f"default: {_ts_json(p['default'])}, section: {_ts_json(ui['section'])}, "
            f"group_tier: {_ts_json(ui['group_tier'])}, "
            f"options: {opts_ts}, min: {_ts_json(p.get('min'))}, max: {_ts_json(p.get('max'))}, "
            f"step: {_ts_json(p.get('step'))}, unit: {_ts_json(ui['unit'])}, "
            f"capability: {_ts_json(p['capability'])}{extra_str} }},"
        )
    lines.extend(
        [
            "];",
            "",
            "export const DEVICE_PREF_SPECS_MAP: Readonly<Record<string, DevicePrefSpecItem>> = "
            "Object.fromEntries(DEVICE_PREF_SPECS_CATALOG.map((s) => [s.key, s]));",
            "",
        ]
    )


def _append_limits_and_wake_words_ts(
    lines: list[str],
    protocol_limits: dict[str, int],
    studio_limits: dict[str, int | float],
    wake_word_presets: list[dict[str, Any]],
) -> None:
    lines.append("export const PROTOCOL_LIMITS = {")
    lines.extend(f"  {k}: {_ts_json(v)}," for k, v in protocol_limits.items())
    lines.extend(["} as const;", ""])

    lines.append("export const STUDIO_LIMITS = {")
    lines.extend(f"  {k}: {_ts_json(v)}," for k, v in studio_limits.items())
    lines.extend(["} as const;", ""])

    lines.extend(
        [
            "export interface WakeWordPresetSpec {",
            "  readonly id: string;",
            "  readonly name: string;",
            "  readonly sensKey: string;",
            "  readonly cutoffKey: string;",
            "  readonly presets: Readonly<{",
            '    "Slightly sensitive": number;',
            '    "Moderately sensitive": number;',
            '    "Very sensitive": number;',
            "  }>;",
            "  readonly verifiedPresets: Readonly<{",
            '    "Slightly sensitive": number;',
            '    "Moderately sensitive": number;',
            '    "Very sensitive": number;',
            "  }>;",
            "}",
            "",
            "export const WAKE_WORD_PRESETS_CATALOG: ReadonlyArray<WakeWordPresetSpec> = [",
        ]
    )
    lines.extend(
        f"  {{id: {_ts_json(preset['id'])}, name: {_ts_json(preset['name'])}, "
        f"sensKey: {_ts_json(preset['sens_key'])}, cutoffKey: {_ts_json(preset['cutoff_key'])}, "
        f"presets: {_ts_json(preset['standalone'])}, verifiedPresets: {_ts_json(preset['verified'])}}},"
        for preset in wake_word_presets
    )
    lines.extend(["];", ""])


def build_typescript_schema(
    protocol_schema: dict[str, Any],
    studio_data: dict[str, Any],
) -> str:
    """Render ha-latter/frontend_src/src/protocol-schema.ts from protocol_v1.json + studio_contract.json."""
    validate_contracts(protocol_schema, studio_data)

    studio_contract = studio_data["studio_contract"]
    catalogs = protocol_schema.get("catalogs", {})
    catalog_ui = studio_data["catalog_ui"]
    defaults = protocol_schema.get("defaults", {})
    world_clock_zones = studio_data["world_clock_zones"]
    device_pref_specs = protocol_schema["device_pref_specs"]
    device_pref_ui = studio_data["device_pref_ui"]

    lines: list[str] = [
        "// AUTO-GENERATED FROM protocol_v1.json + studio_contract.json BY tools/gen_studio_schema.py — DO NOT EDIT MANUALLY.",
        "",
        f"export const STUDIO_REV = {int(studio_contract['studio_rev'])};",
        f"export const PROTOCOL_REV = {int(protocol_schema.get('protocol_rev', 1))};",
        f"export const MIN_PROTOCOL_REV = {int(protocol_schema.get('min_protocol_rev', 1))};",
        "",
        "export const PROTOCOL_CAP_BITS = {",
        *(
            f"  {_ts_json(str(k))}: {int(v)},"
            for k, v in (protocol_schema.get("capabilities") or {}).items()
        ),
        "} as const;",
        "",
    ]
    _append_limits_and_wake_words_ts(
        lines,
        protocol_schema["limits"],
        studio_data["limits"],
        protocol_schema["wake_word_presets"],
    )
    lines.extend(
        [
            "export const ALLOWED_DEVICE_ACTIONS: ReadonlyArray<string> = [",
            *(f"  {_ts_json(str(act))}," for act in studio_contract["allowed_device_actions"]),
            "];",
            "",
            "const SYSTEM_WS_COMMAND_LIST = [",
            *(f"  {_ts_json(str(cmd))}," for cmd in studio_contract["system_commands"]),
            "] as const;",
            "",
            "export type SystemWsCommand = (typeof SYSTEM_WS_COMMAND_LIST)[number];",
            "",
            "export const SYSTEM_WS_COMMANDS: ReadonlySet<string> = new Set(SYSTEM_WS_COMMAND_LIST);",
            "",
            "const DEVICE_WS_COMMAND_LIST = [",
            *(f"  {_ts_json(str(cmd))}," for cmd in studio_contract["device_commands"]),
            "] as const;",
            "",
            "export type DeviceWsCommand = (typeof DEVICE_WS_COMMAND_LIST)[number];",
            "",
            "export const DEVICE_WS_COMMANDS: ReadonlySet<string> = new Set(DEVICE_WS_COMMAND_LIST);",
            "",
            "export const GROUP_DRIFT_EXEMPT_KEYS: ReadonlySet<string> = new Set([",
            *(f"  {_ts_json(str(key))}," for key in studio_contract["group_drift_exempt_keys"]),
            "]);",
            "",
        ]
    )

    _append_catalogs_ts(lines, catalogs, catalog_ui)
    _append_shortcut_domain_actions_ts(lines, studio_data["shortcut_domain_actions"])
    _append_group_archetypes_ts(lines, studio_data["group_archetypes"])
    _append_world_clocks_ts(lines, world_clock_zones)
    _append_device_pref_specs_ts(lines, device_pref_specs, device_pref_ui)

    for key, val in defaults.items():
        if key in _UNUSED_TS_DEFAULTS:
            continue
        const_name = f"DEFAULT_{key.upper()}"
        lines.append(f"export const {const_name} = {_ts_json(val)};")
        if key in _CSV_DEFAULT_KEYS:
            tokens = [t.strip() for t in str(val).split(",") if t.strip()]
            lines.append(f"export const DEFAULT_{key.upper()}_TOKENS: ReadonlyArray<string> = [")
            lines.extend(f"  {_ts_json(tok)}," for tok in tokens)
            lines.extend(["];", ""])
        else:
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for generating or checking frontend_src/src/protocol-schema.ts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify protocol-schema.ts matches protocol_v1.json + studio_contract.json without writing.",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    comp_dir = repo_root / "custom_components" / "latter"
    protocol_path = comp_dir / "protocol_v1.json"
    studio_path = comp_dir / "studio_contract.json"
    ts_path = repo_root / "frontend_src" / "src" / "protocol-schema.ts"

    protocol_schema = json.loads(protocol_path.read_text(encoding="utf-8"))
    studio_data = json.loads(studio_path.read_text(encoding="utf-8"))
    expected_ts = build_typescript_schema(protocol_schema, studio_data)

    if args.check:
        if not ts_path.is_file() or ts_path.read_text(encoding="utf-8") != expected_ts:
            print(
                f"[STUDIO SCHEMA DRIFT] {ts_path} is out of date with {protocol_path.name} + {studio_path.name}",
                file=sys.stderr,
            )
            return 1
        return 0

    ts_path.parent.mkdir(parents=True, exist_ok=True)
    ts_path.write_text(expected_ts, encoding="utf-8", newline="\n")
    print(f"Generated {ts_path.name} from {protocol_path.name} + {studio_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
