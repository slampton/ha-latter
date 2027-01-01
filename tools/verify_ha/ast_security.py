"""AST security, bound-identity, public-services vs RPC, redaction, and Zero-WAN checks."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re
from typing import Final

MIN_SERVICE_CALL_ARGS: Final = 2
EXPECTED_PUBLIC_SERVICES: Final[frozenset[str]] = frozenset(
    {
        "notify",
        "intercom_broadcast",
        "set_active_area",
        "set_active_speaker",
        "reset_device",
        "navigate",
        "dump_ble_diagnostics",
    }
)

REQUIRED_REDACTED_KEYS: Final[frozenset[str]] = frozenset(
    {
        "alert_camera_url",
        "art_url",
        "ble_beacon_uuid",
        "ble_target_address",
        "camera_snapshot_url",
        "camera_stream_url",
        "hmac_secret_hex",
        "mac",
        "payload",
        "screensaver_photo_url",
        "security_pin",
        "security_pin_hash",
        "system_ble_uuid",
        "wallpaper_url",
        "ws_url",
    }
)

ZERO_WAN_RE: Final = re.compile(
    r"(?:lrclib\.net|wikipedia\.org|openstreetmap\.org|nominatim|https://[a-zA-Z0-9])",
    re.IGNORECASE,
)


def call_attr_chain(node: ast.AST) -> str:
    """Flatten `a.b.c` attribute chains for AST call inspection."""
    parts: list[str] = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return ".".join(reversed(parts))


def _check_global_state_listener(
    rel: str,
    node: ast.Call,
    failures: list[str],
) -> None:
    if not node.args:
        return
    ev_arg = node.args[0]
    is_global_state_changed = (
        call_attr_chain(ev_arg).rsplit(".", 1)[-1] == "EVENT_STATE_CHANGED"
        or (isinstance(ev_arg, ast.Constant) and ev_arg.value == "state_changed")
    )
    if is_global_state_changed and rel != "custom_components/latter/hub_registry.py":
        failures.append(
            f"[TARGETED LISTENERS] {rel}:{node.lineno} subscribes to global "
            "EVENT_STATE_CHANGED outside hub_registry.py (AreaStateIndex)"
        )


def _check_call_node(
    rel: str,
    node: ast.Call,
    exception_keys: set[str],
    failures: list[str],
) -> None:
    chain = call_attr_chain(node.func)
    func_tail = chain.rsplit(".", 1)[-1]

    if func_tail == "async_listen":
        _check_global_state_listener(rel, node, failures)

    if func_tail in {"ServiceValidationError", "HomeAssistantError"}:
        tk_kw = next((kw for kw in node.keywords if kw.arg == "translation_key"), None)
        if tk_kw is None:
            failures.append(
                f"[EXCEPTION TRANSLATIONS] {rel}:{node.lineno} calls {func_tail}() "
                "without translation_key= (must translate via strings.json['exceptions'])"
            )
        elif (
            isinstance(tk_kw.value, ast.Constant)
            and isinstance(tk_kw.value.value, str)
            and tk_kw.value.value not in exception_keys
        ):
            failures.append(
                f"[EXCEPTION TRANSLATIONS] {rel}:{node.lineno} passes unknown "
                f"translation_key={tk_kw.value.value!r} to {func_tail}() "
                "(missing from strings.json['exceptions'])"
            )

    if func_tail in {"async_call", "has_service"} and len(node.args) >= MIN_SERVICE_CALL_ARGS:
        dom_arg, svc_arg = node.args[0], node.args[1]
        if isinstance(dom_arg, ast.Constant) and dom_arg.value == "esphome":
            if isinstance(svc_arg, (ast.JoinedStr, ast.BinOp)):
                failures.append(
                    f"[NO UNBOUND SERVICE] {rel}:{node.lineno} constructs unbound "
                    "esphome service string (must resolve via esphome_service())"
                )
            elif (
                isinstance(svc_arg, ast.Call)
                and isinstance(svc_arg.func, ast.Attribute)
                and svc_arg.func.attr == "format"
            ):
                failures.append(
                    f"[NO UNBOUND SERVICE] {rel}:{node.lineno} formats unbound "
                    "esphome service string"
                )

        if (
            isinstance(dom_arg, ast.Constant)
            and dom_arg.value in {"lock", "alarm_control_panel"}
            and isinstance(svc_arg, ast.Constant)
            and svc_arg.value == "toggle"
        ):
            failures.append(
                f"[SECURITY VERBS] {rel}:{node.lineno} dispatches forbidden "
                f"'toggle' on {dom_arg.value}"
            )

    if func_tail == "async_update_entity":
        failures.append(
            f"[VOICE FOLLOWS ME] {rel}:{node.lineno} calls async_update_entity() "
            "(foreign entity mutation forbidden; area_id= strictly banned)"
        )


def _check_area_sync_and_verbs(
    latter_dir: Path,
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    area_sync_sites: list[str] = []
    allowed_sync_rel = "custom_components/latter/areas/sync.py"
    for rel, tree in sorted(parsed_trees.items()):
        for top in ast.walk(tree):
            if not isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for sub in ast.walk(top):
                if not isinstance(sub, ast.Call):
                    continue
                tail = call_attr_chain(sub.func).rsplit(".", 1)[-1]
                if tail != "async_update_device":
                    continue
                kw_names = {kw.arg for kw in sub.keywords if kw.arg}
                if "area_id" in kw_names:
                    area_sync_sites.append(f"{rel}:{top.name}")
                    if rel != allowed_sync_rel or top.name != "sync_esphome_device_area":
                        failures.append(
                            f"[VOICE FOLLOWS ME] {rel}:{sub.lineno} updates device area_id "
                            f"outside {allowed_sync_rel}:sync_esphome_device_area"
                        )
    if not area_sync_sites:
        failures.append(
            f"[VOICE FOLLOWS ME] sync_esphome_device_area() in {allowed_sync_rel} "
            "not found or missing area_id update"
        )

    actions_path = latter_dir / "areas" / "actions.py"
    actions_txt = actions_path.read_text(encoding="utf-8") if actions_path.is_file() else ""
    if (
        '"alarm_control_panel"' not in actions_txt
        or '"lock"' not in actions_txt
        or "explicit_action_required" not in actions_txt
    ):
        failures.append(
            "[SECURITY VERBS] areas/actions.py must enforce explicit_action_required "
            "on lock and alarm_control_panel"
        )


def _check_diagnostics_redaction(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    diag_rel = "custom_components/latter/diagnostics.py"
    diag_tree = parsed_trees.get(diag_rel)
    if diag_tree is None:
        failures.append(f"[DIAGNOSTICS REDACT] {diag_rel} is missing")
        return

    redacted_keys: set[str] = set()
    diag_funcs: dict[str, ast.AsyncFunctionDef] = {}
    for node in diag_tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            is_redact_const = any(
                isinstance(t, ast.Name) and t.id == "REDACTED_FIELD_KEYS" for t in targets
            )
            if is_redact_const and node.value:
                redacted_keys.update(
                    sub.value
                    for sub in ast.walk(node.value)
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str)
                )
        elif isinstance(node, ast.AsyncFunctionDef):
            diag_funcs[node.name] = node

    missing_redact = REQUIRED_REDACTED_KEYS - redacted_keys
    if missing_redact:
        failures.append(
            "[DIAGNOSTICS REDACT] diagnostics.py REDACTED_FIELD_KEYS missing "
            f"{sorted(missing_redact)}"
        )
    for fn_name in ("async_get_config_entry_diagnostics", "async_get_device_diagnostics"):
        fn_node = diag_funcs.get(fn_name)
        if fn_node is None:
            failures.append(f"[DIAGNOSTICS REDACT] diagnostics.py missing {fn_name}()")
            continue
        called_names = {
            call_attr_chain(c.func).rsplit(".", 1)[-1]
            for c in ast.walk(fn_node)
            if isinstance(c, ast.Call)
        }
        if not {"async_redact_data", "sanitize_diagnostics_payload"}.issubset(called_names):
            failures.append(
                f"[DIAGNOSTICS REDACT] diagnostics.py:{fn_name}() must call both "
                "async_redact_data and sanitize_diagnostics_payload"
            )


def _extract_string_tuple_assign(tree: ast.Module, name: str) -> set[str]:
    values: set[str] = set()
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.value is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(isinstance(t, ast.Name) and t.id == name for t in targets):
            for elt in ast.walk(node.value):
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    values.add(elt.value)
    return values


def _check_service_schema_parity(latter_dir: Path, failures: list[str]) -> None:
    services_yaml = latter_dir / "services.yaml"
    const_path = latter_dir / "const.py"
    proto_path = latter_dir / "protocol_v1.json"
    studio_contract_path = latter_dir / "studio_contract.json"

    if not services_yaml.is_file():
        failures.append("[HA QUALITY] custom_components/latter/services.yaml is missing")
    else:
        yaml_services = set(
            re.findall(r"(?m)^([a-z][a-z0-9_]*):\s*$", services_yaml.read_text(encoding="utf-8"))
        )
        if yaml_services != EXPECTED_PUBLIC_SERVICES:
            failures.append(
                f"[PUBLIC SERVICES] services.yaml keys ({sorted(yaml_services)}) != "
                f"canonical 7 PUBLIC_SERVICES ({sorted(EXPECTED_PUBLIC_SERVICES)})"
            )

    const_txt = const_path.read_text(encoding="utf-8") if const_path.is_file() else ""
    const_svcs = set(
        re.findall(
            r'(?m)^SERVICE_[A-Z0-9_]+(?:\s*:\s*[^=\r\n]+)?\s*=\s*"([a-z0-9_]+)"',
            const_txt,
        )
    )
    const_rpcs = set(
        re.findall(
            r'(?m)^RPC_[A-Z0-9_]+(?:\s*:\s*[^=\r\n]+)?\s*=\s*"([a-z0-9_]+)"',
            const_txt,
        )
    )
    if const_svcs != EXPECTED_PUBLIC_SERVICES:
        failures.append(
            f"[PUBLIC SERVICES] const.py SERVICE_* values ({sorted(const_svcs)}) != "
            f"canonical 7 PUBLIC_SERVICES ({sorted(EXPECTED_PUBLIC_SERVICES)})"
        )

    if not studio_contract_path.is_file():
        failures.append("[STUDIO CONTRACT] custom_components/latter/studio_contract.json is missing")
    else:
        studio_data = json.loads(studio_contract_path.read_text(encoding="utf-8"))
        studio_ha_svcs = set(studio_data.get("ha_services", {}).keys())
        if studio_ha_svcs != EXPECTED_PUBLIC_SERVICES:
            failures.append(
                f"[PUBLIC SERVICES] studio_contract.json ha_services ({sorted(studio_ha_svcs)}) != "
                f"PUBLIC_SERVICES ({sorted(EXPECTED_PUBLIC_SERVICES)})"
            )

    if proto_path.is_file():
        proto_data = json.loads(proto_path.read_text(encoding="utf-8"))
        proto_rpcs = set(proto_data.get("rpc_methods", {}).keys())
        if const_rpcs != proto_rpcs:
            failures.append(
                "[RPC DISPATCHER] const.py RPC_* constants != protocol_v1.json rpc_methods "
                f"(diff={sorted(const_rpcs ^ proto_rpcs)})"
            )


def _check_services_and_rpc_split(
    latter_dir: Path,
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Enforce exact 7 public services vs private LatterRpcDispatcher."""
    _check_service_schema_parity(latter_dir, failures)
    pub_rel = "custom_components/latter/services/public_actions.py"
    disp_rel = "custom_components/latter/services/rpc_dispatcher.py"
    reg_calls = 0
    for rel, tree in sorted(parsed_trees.items()):
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and call_attr_chain(node.func).endswith(
                "services.async_register"
            ):
                reg_calls += 1
                if rel != pub_rel:
                    failures.append(
                        f"[PUBLIC SERVICES] {rel}:{node.lineno} calls services.async_register "
                        f"outside {pub_rel}"
                    )
    if reg_calls != len(EXPECTED_PUBLIC_SERVICES):
        failures.append(
            f"[PUBLIC SERVICES] Expected {len(EXPECTED_PUBLIC_SERVICES)} "
            f"hass.services.async_register calls in {pub_rel}, found {reg_calls}"
        )

    disp_tree = parsed_trees.get(disp_rel)
    has_dispatcher = disp_tree is not None and any(
        isinstance(n, ast.ClassDef) and n.name == "LatterRpcDispatcher"
        for n in disp_tree.body
    )
    if not has_dispatcher:
        failures.append(
            f"[RPC DISPATCHER] {disp_rel} must define class LatterRpcDispatcher"
        )


_ALLOWED_UNAUTH_HTTP_VIEW_RELS: Final[frozenset[str]] = frozenset(
    {
        "custom_components/latter/http/proxy_views.py",
        "custom_components/latter/http/wallpaper_views.py",
        "custom_components/latter/http/camera_views.py",
        "custom_components/latter/http/intercom_views.py",
    }
)

_RPC_DELEGATED_HELPERS: Final[dict[str, tuple[tuple[str, str, str], ...]]] = {
    "music_browse": (
        (
            "custom_components/latter/services/rpc_dispatcher.py",
            "LatterRpcDispatcher._fetch_music_browse_items",
            "data",
        ),
    ),
    "device_telemetry": (
        (
            "custom_components/latter/coordinator/hello_manifest.py",
            "apply_device_telemetry_update",
            "payload",
        ),
    ),
    "calendar_create_event": (
        (
            "custom_components/latter/services/rpc_slots.py",
            "async_execute_calendar_create_event",
            "data",
        ),
        (
            "custom_components/latter/services/rpc_slots.py",
            "_parse_calendar_event_window",
            "data",
        ),
    ),
    "calendar_delete_event": (
        (
            "custom_components/latter/services/rpc_slots.py",
            "async_execute_calendar_delete_event",
            "data",
        ),
    ),
}


def _find_ast_func(
    parsed_trees: dict[str, ast.Module], rel: str, qualname: str
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    tree = parsed_trees.get(rel)
    if tree is None:
        return None
    if "." in qualname:
        cls_name, fn_name = qualname.split(".", 1)
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == cls_name:
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == fn_name:
                        return item
        return None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == qualname:
            return node
    return None


def _collect_dict_get_keys(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef, param_name: str
) -> set[str]:
    keys: set[str] = set()
    for node in ast.walk(fn_node):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == param_name
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            keys.add(node.args[0].value)
    return keys


def _check_rpc_field_parity(
    latter_dir: Path,
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    proto_path = latter_dir / "protocol_v1.json"
    if not proto_path.is_file():
        return
    proto_data = json.loads(proto_path.read_text(encoding="utf-8"))
    rpc_methods: dict[str, dict[str, object]] = proto_data.get("rpc_methods", {})
    disp_rel = "custom_components/latter/services/rpc_dispatcher.py"
    for method, spec in sorted(rpc_methods.items()):
        raw_fields = spec.get("fields", [])
        declared = {str(f) for f in raw_fields} if isinstance(raw_fields, list) else set()
        fn_node = _find_ast_func(parsed_trees, disp_rel, f"LatterRpcDispatcher._rpc_{method}")
        if fn_node is None:
            failures.append(
                f"[RPC FIELD PARITY] {disp_rel} missing LatterRpcDispatcher._rpc_{method}"
            )
            continue
        read_keys = _collect_dict_get_keys(fn_node, "data")
        for helper_rel, helper_qual, param_name in _RPC_DELEGATED_HELPERS.get(method, ()):
            helper_fn = _find_ast_func(parsed_trees, helper_rel, helper_qual)
            if helper_fn is not None:
                read_keys |= _collect_dict_get_keys(helper_fn, param_name)
        extra = read_keys - declared
        missing = declared - read_keys
        if extra:
            failures.append(
                f"[RPC FIELD PARITY] _rpc_{method} reads undeclared RPC keys {sorted(extra)} "
                "(not in protocol_v1.json rpc_methods)"
            )
        if missing:
            failures.append(
                f"[RPC FIELD PARITY] _rpc_{method} never reads declared RPC keys {sorted(missing)}"
            )


def _extract_dict_literal_keys(node: ast.AST) -> set[str] | None:
    if not isinstance(node, ast.Dict):
        return None
    keys: set[str] = set()
    for k in node.keys:
        if k is None:
            return None
        if isinstance(k, ast.Constant) and isinstance(k.value, str):
            keys.add(k.value)
        else:
            return None
    return keys


def _collect_fn_service_and_dict_vars(
    rel: str,
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    device_actions: dict[str, dict[str, object]],
    failures: list[str],
) -> tuple[dict[str, str], dict[str, set[str]]]:
    svc_var_to_action: dict[str, str] = {}
    dict_var_to_keys: dict[str, set[str]] = {}
    for node in ast.walk(fn):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.value is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if len(targets) != 1 or not isinstance(targets[0], ast.Name):
            continue
        var_name = targets[0].id
        val = node.value
        if (
            isinstance(val, ast.Call)
            and call_attr_chain(val.func).rsplit(".", 1)[-1] == "esphome_service"
            and len(val.args) >= 3
            and isinstance(val.args[2], ast.Constant)
            and isinstance(val.args[2].value, str)
        ):
            action_name = val.args[2].value
            svc_var_to_action[var_name] = action_name
            if action_name not in device_actions:
                failures.append(
                    f"[DEVICE ACTION PARITY] {rel}:{val.lineno} resolves undeclared "
                    f"device action {action_name!r}"
                )
        lit_keys = _extract_dict_literal_keys(val)
        if lit_keys is not None:
            dict_var_to_keys[var_name] = lit_keys
    return svc_var_to_action, dict_var_to_keys


def _verify_esphome_call_payload(
    rel: str,
    node: ast.Call,
    action_name: str,
    device_actions: dict[str, dict[str, object]],
    dict_var_to_keys: dict[str, set[str]],
    failures: list[str],
) -> None:
    spec = device_actions.get(action_name)
    if not isinstance(spec, dict):
        return
    raw_vars = spec.get("variables", {})
    allowed_keys = set(raw_vars.keys()) if isinstance(raw_vars, dict) else set()
    payload_arg: ast.AST | None = node.args[2] if len(node.args) >= 3 else next(
        (kw.value for kw in node.keywords if kw.arg == "service_data"),
        None,
    )
    if payload_arg is None:
        return
    sent_keys = _extract_dict_literal_keys(payload_arg)
    if sent_keys is None and isinstance(payload_arg, ast.Name):
        sent_keys = dict_var_to_keys.get(payload_arg.id)
    if sent_keys is not None and sent_keys != allowed_keys:
        failures.append(
            f"[DEVICE ACTION PARITY] {rel}:{node.lineno} call to {action_name} "
            f"payload keys {sorted(sent_keys)} != protocol {sorted(allowed_keys)}"
        )


def _check_outbound_device_action_payloads(
    latter_dir: Path,
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    proto_path = latter_dir / "protocol_v1.json"
    if not proto_path.is_file():
        return
    proto_data = json.loads(proto_path.read_text(encoding="utf-8"))
    device_actions: dict[str, dict[str, object]] = proto_data.get("device_actions", {})

    for rel, tree in sorted(parsed_trees.items()):
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            svc_var_to_action, dict_var_to_keys = _collect_fn_service_and_dict_vars(
                rel, fn, device_actions, failures
            )
            if not svc_var_to_action:
                continue
            for node in ast.walk(fn):
                if (
                    isinstance(node, ast.Call)
                    and call_attr_chain(node.func).rsplit(".", 1)[-1] == "async_call"
                    and len(node.args) >= 2
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value == "esphome"
                    and isinstance(node.args[1], ast.Name)
                    and node.args[1].id in svc_var_to_action
                ):
                    _verify_esphome_call_payload(
                        rel,
                        node,
                        svc_var_to_action[node.args[1].id],
                        device_actions,
                        dict_var_to_keys,
                        failures,
                    )


def _check_ffmpeg_whitelist_and_unauth_views(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    transcode_rel = "custom_components/latter/cameras/transcode.py"
    transcode_tree = parsed_trees.get(transcode_rel)
    whitelist_val: str | None = None
    if transcode_tree is not None:
        for node in transcode_tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(
                node.value, ast.Constant
            ) and isinstance(node.value.value, str):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(t, ast.Name) and t.id == "FFMPEG_PROTOCOL_WHITELIST" for t in targets):
                    whitelist_val = node.value.value
                    break
    if not whitelist_val:
        failures.append(
            f"[SECURITY] {transcode_rel} must define non-empty string constant FFMPEG_PROTOCOL_WHITELIST"
        )
    else:
        tokens = {tok.strip().lower() for tok in whitelist_val.split(",") if tok.strip()}
        forbidden = tokens & {"file", "data"}
        if forbidden or not tokens:
            failures.append(
                f"[SECURITY] {transcode_rel} FFMPEG_PROTOCOL_WHITELIST contains forbidden protocols "
                f"{sorted(forbidden)}"
            )

    for rel, tree in sorted(parsed_trees.items()):
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            for stmt in node.body:
                if not isinstance(stmt, (ast.Assign, ast.AnnAssign)) or stmt.value is None:
                    continue
                targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                if (
                    any(isinstance(t, ast.Name) and t.id == "requires_auth" for t in targets)
                    and isinstance(stmt.value, ast.Constant)
                    and stmt.value.value is False
                    and rel not in _ALLOWED_UNAUTH_HTTP_VIEW_RELS
                ):
                    failures.append(
                        f"[SECURITY] {rel}:{stmt.lineno} defines unauthenticated HTTP view "
                        f"{node.name} outside allowed signed-HTTP view modules"
                    )

    for rel in sorted(_ALLOWED_UNAUTH_HTTP_VIEW_RELS):
        tree = parsed_trees.get(rel)
        if tree is None:
            failures.append(f"[SECURITY] Missing expected signed-HTTP view module {rel}")
            continue
        called_tails = {
            call_attr_chain(n.func).rsplit(".", 1)[-1]
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
        }
        failures.extend(
            f"[SECURITY] {rel} must enforce {req_call}() on unauthenticated HTTP views"
            for req_call in ("verify_resource", "is_private_or_loopback_client")
            if req_call not in called_tails
        )


def _check_http_and_runtime_sources(
    root: Path,
    latter_dir: Path,
    all_latter_py: list[Path],
    failures: list[str],
) -> None:
    http_dir = latter_dir / "http"
    signing_py = http_dir / "signing.py"
    if not signing_py.is_file():
        failures.append("[SECURITY] custom_components/latter/http/signing.py is missing")
    else:
        http_combined = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted(http_dir.glob("*.py"))
        )
        if (
            "verify_resource(" not in http_combined
            or "intercom_ws:" not in http_combined
            or "intercom_tx:" not in http_combined
        ):
            failures.append(
                "[SECURITY] custom_components/latter/http/ must verify HMAC resource "
                "signatures including intercom_ws and intercom_tx params"
            )

    for pf in all_latter_py:
        ptxt = pf.read_text(encoding="utf-8")
        rel = pf.relative_to(root).as_posix()
        if re.search(r"\bsocket\.socket\s*\(", ptxt):
            failures.append(
                f"[EVENT LOOP] {rel} opens a raw socket; use async HA network helpers"
            )
        if re.search(r"\bself\.device_entry\s*=", ptxt):
            failures.append(
                f"[DEVICE REGISTRY] {rel} assigns self.device_entry directly (forbidden)"
            )
        if re.search(r"\.states\.async_all\s*\(", ptxt):
            failures.append(
                f"[AREA STATE INDEX] {rel} calls hass.states.async_all() (use AreaStateIndex)"
            )
        if re.search(r"\bDataUpdateCoordinator\b", ptxt):
            failures.append(
                f"[PUSH COORDINATOR] {rel} references DataUpdateCoordinator "
                "(use pure push coordinator)"
            )
        m_wan = ZERO_WAN_RE.search(ptxt)
        if m_wan:
            failures.append(
                f"[ZERO WAN] {rel} contains forbidden cloud/WAN endpoint "
                f"reference {m_wan.group(0)!r}"
            )


_PLATFORM_RELS: Final[frozenset[str]] = frozenset(
    {
        "custom_components/latter/binary_sensor.py",
        "custom_components/latter/button.py",
        "custom_components/latter/device_tracker.py",
        "custom_components/latter/light.py",
        "custom_components/latter/number.py",
        "custom_components/latter/select.py",
        "custom_components/latter/sensor.py",
        "custom_components/latter/switch.py",
    }
)


def _is_raw_domain_key(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id == "DOMAIN") or (
        isinstance(node, ast.Constant) and node.value == "latter"
    )


def _check_hass_data_and_entity_naming(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Enforce typed `HassKey` / `entry.runtime_data` and native HA 2026.11 entity naming."""
    for rel, tree in sorted(parsed_trees.items()):
        is_platform = rel in _PLATFORM_RELS
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Subscript)
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == "data"
                and _is_raw_domain_key(node.slice)
            ):
                failures.append(
                    f"[NO UNTYPED HASS DATA] {rel}:{node.lineno} indexes untyped "
                    "hass.data[DOMAIN] (use entry.runtime_data or get_domain_data())"
                )
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"get", "setdefault", "pop"}
                and isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == "data"
                and node.args
                and _is_raw_domain_key(node.args[0])
            ):
                failures.append(
                    f"[NO UNTYPED HASS DATA] {rel}:{node.lineno} calls untyped "
                    f"hass.data.{node.func.attr}(DOMAIN) (use entry.runtime_data or get_domain_data())"
                )
            elif is_platform and isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                failures.extend(
                    f"[NO MANUAL ENTITY ID] {rel}:{node.lineno} assigns self.entity_id "
                    "(rely on _attr_has_entity_name + translation_key)"
                    for target in targets
                    if isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                    and target.attr == "entity_id"
                )


def _is_dead_alias(target_name: str, value_name: str, defined_defs: set[str]) -> bool:
    if target_name.startswith("_") and not target_name.startswith("__"):
        return (
            target_name[1:] == value_name
            or target_name.removeprefix("_async_") == value_name
            or value_name in defined_defs
        )
    return (
        not target_name.startswith("_")
        and not value_name.startswith("_")
        and value_name in defined_defs
    )


def _check_no_dead_private_aliases(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Forbid dead `_foo = foo`, `_async_foo = foo`, and public same-scope def/class aliases."""
    for rel, tree in sorted(parsed_trees.items()):
        scopes: list[tuple[str, list[ast.stmt]]] = [("", tree.body)]
        scopes.extend(
            (f"{node.name}.", node.body)
            for node in tree.body
            if isinstance(node, ast.ClassDef)
        )
        for prefix, stmts in scopes:
            defined_defs = {
                n.name
                for n in stmts
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            }
            for stmt in stmts:
                if (
                    isinstance(stmt, ast.Assign)
                    and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and isinstance(stmt.value, ast.Name)
                ):
                    target_name = stmt.targets[0].id
                    value_name = stmt.value.id
                    if _is_dead_alias(target_name, value_name, defined_defs):
                        failures.append(
                            f"[NO DEAD ALIASES] {rel}:{stmt.lineno} defines forbidden "
                            f"alias {prefix}{target_name} = {value_name}"
                        )


def _check_backup_system_key_parity(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Verify `setting_specs.py` is the single source of truth and never exports `security_pin_hash`."""
    specs_tree = parsed_trees.get("custom_components/latter/setting_specs.py")
    if specs_tree is None:
        failures.append("[BACKUP PARITY] custom_components/latter/setting_specs.py is missing")
        return

    global_keys: set[str] = set()
    sys_setting_keys: set[str] = set()
    backup_extra_keys: set[str] = set()
    for node in ast.walk(specs_tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "SettingSpec"
            and len(node.args) >= 3
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value == "system"
        ):
            key = node.args[0].value
            kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            exportable = not (
                isinstance(kw_map.get("exportable"), ast.Constant)
                and kw_map["exportable"].value is False
            )
            backup_extra = (
                isinstance(kw_map.get("backup_extra"), ast.Constant)
                and kw_map["backup_extra"].value is True
            )
            if exportable:
                global_keys.add(key)
                if backup_extra:
                    backup_extra_keys.add(key)
                else:
                    sys_setting_keys.add(key)

    covered = sys_setting_keys | backup_extra_keys
    if "security_pin_hash" in covered or "security_pin_hash" in global_keys:
        failures.append(
            "[BACKUP PARITY] security_pin_hash must never appear in GLOBAL_CONFIG_KEYS or backup cleaners"
        )
    if not global_keys:
        failures.append("[BACKUP PARITY] setting_specs.py defines zero exportable system keys")
    missing = global_keys - covered
    extra = covered - global_keys
    if missing or extra:
        failures.append(
            "[BACKUP PARITY] SYSTEM_SETTING_KEYS | BACKUP_EXTRA_SYSTEM_KEYS != GLOBAL_CONFIG_KEYS "
            f"(missing={sorted(missing)}, extra={sorted(extra)})"
        )
    for rel, mod_name in (
        ("custom_components/latter/const.py", "setting_specs"),
        ("custom_components/latter/studio/settings_cleaners.py", "setting_specs"),
        ("custom_components/latter/backup.py", "setting_specs"),
        ("custom_components/latter/studio/state_gates.py", "setting_specs"),
    ):
        tree = parsed_trees.get(rel)
        if tree is None:
            continue
        imported = any(
            isinstance(n, ast.ImportFrom) and n.module == mod_name for n in tree.body
        )
        if not imported:
            failures.append(
                f"[BACKUP PARITY] {rel} must import unified key sets from setting_specs.py"
            )


_CORE_REV_LITERAL_RE: Final = re.compile(r"\b2026\d{6}\b")
_PRESENCE_ENTITY_MODULES: Final[tuple[str, ...]] = (
    "custom_components/latter/sensor.py",
    "custom_components/latter/binary_sensor.py",
    "custom_components/latter/device_tracker.py",
)


def _check_presence_unrecorded_attrs(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Require presence entity modules to import `PRESENCE_UNRECORDED_ATTRS` from `.const`."""
    for rel in _PRESENCE_ENTITY_MODULES:
        tree = parsed_trees.get(rel)
        if tree is None:
            continue
        imported = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "const"
            and any(alias.name == "PRESENCE_UNRECORDED_ATTRS" for alias in node.names)
            for node in tree.body
        )
        if not imported:
            failures.append(
                f"[RECORDER HYGIENE] {rel} must import PRESENCE_UNRECORDED_ATTRS from .const"
            )


def _check_bus_fire_and_subprocess_calls(
    rel: str,
    tree: ast.Module,
    failures: list[str],
) -> None:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        chain = call_attr_chain(node.func)
        tail = chain.rsplit(".", 1)[-1]
        if tail == "async_fire" and chain.endswith("bus.async_fire"):
            payload = node.args[1] if len(node.args) >= MIN_SERVICE_CALL_ARGS else None
            if isinstance(payload, ast.Dict) and any(
                isinstance(k, ast.Constant) and k.value == "camera_url"
                for k in payload.keys
            ):
                failures.append(
                    f"[EVENT HYGIENE] {rel}:{node.lineno} fires signed 'camera_url' "
                    "in hass.bus.async_fire payload"
                )
        elif tail == "create_subprocess_exec":
            stdin_kw = next((kw for kw in node.keywords if kw.arg == "stdin"), None)
            if stdin_kw is None or "DEVNULL" not in call_attr_chain(stdin_kw.value):
                failures.append(
                    f"[FFMPEG STDIN] {rel}:{node.lineno} calls create_subprocess_exec "
                    "without stdin=asyncio.subprocess.DEVNULL"
                )


def _check_ble_hotpath_and_yaml_rev(
    latter_dir: Path,
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    for rel, tree in sorted(parsed_trees.items()):
        _check_bus_fire_and_subprocess_calls(rel, tree, failures)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                failures.extend(
                    f"[BLE HOTPATH] {rel}:{sub.lineno} imports bluetooth inside "
                    f"function {node.name}() (use top-level import)"
                    for sub in ast.walk(node)
                    if isinstance(sub, ast.ImportFrom)
                    and sub.module == "homeassistant.components"
                    and any(a.name == "bluetooth" for a in sub.names)
                )
    for fname in ("services.yaml", "strings.json"):
        fpath = latter_dir / fname
        if fpath.is_file() and _CORE_REV_LITERAL_RE.search(
            fpath.read_text(encoding="utf-8")
        ):
            failures.append(
                f"[NO STALE REV] custom_components/latter/{fname} contains hardcoded "
                "core_rev literal (2026xxxxxx)"
            )


_STUDIO_ENTITY_CLEANER_RELS: Final[tuple[str, ...]] = (
    "custom_components/latter/studio/cleaner_types.py",
    "custom_components/latter/studio/area_settings_cleaners.py",
    "custom_components/latter/studio/device_settings_cleaners.py",
    "custom_components/latter/studio/settings_cleaners.py",
)

_STUDIO_ENTITY_CLEANER_PREFIX: Final = "custom_components/latter/studio/domains/"

_BANNED_ENTITY_DOMAIN_PREFIXES: Final[frozenset[str]] = frozenset(
    {
        "camera.",
        "person.",
        "media_player.",
        "remote.",
        "sensor.",
        "lock.",
        "cover.",
        "weather.",
        "alarm_control_panel.",
        "climate.",
        "vacuum.",
        "calendar.",
        "light.",
        "switch.",
        "fan.",
        "scene.",
        "input_boolean.",
    }
)


def _check_studio_entity_cleaners(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Ban raw `.startswith('<domain>.')` entity checks in Studio cleaners/commands."""
    target_rels = sorted(
        rel
        for rel in parsed_trees
        if rel in _STUDIO_ENTITY_CLEANER_RELS
        or rel.startswith(_STUDIO_ENTITY_CLEANER_PREFIX)
    )
    for rel in target_rels:
        tree = parsed_trees[rel]
        for node in ast.walk(tree):
            if (
                not isinstance(node, ast.Call)
                or not isinstance(node.func, ast.Attribute)
                or node.func.attr != "startswith"
            ):
                continue
            for arg in node.args:
                failures.extend(
                    f"[STUDIO ENTITY CLEANERS] {rel}:{node.lineno} calls "
                    f".startswith({sub.value!r}) — route entity-ID validation "
                    "through clean_entity_id()"
                    for sub in ast.walk(arg)
                    if isinstance(sub, ast.Constant)
                    and isinstance(sub.value, str)
                    and sub.value in _BANNED_ENTITY_DOMAIN_PREFIXES
                )


_ALLOWED_SPEAKER_WRITERS: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("coordinator/media_state.py", "__init__"),
        ("coordinator/media_state.py", "apply_active_speaker_change"),
    }
)
_ALLOWED_SUBENTRY_WRITERS: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("coordinator/hello_prefs.py", "update_device_config"),
        ("coordinator/device_sync.py", "sync_ha_device_name"),
    }
)
_ALLOWED_LOCKED_CONFIG_HELPERS: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("backup.py", "_async_apply_device_snapshot_locked"),
        ("coordinator/hello_prefs.py", "async_mutate_device_config_locked"),
        ("groups/device_groups.py", "_async_apply_group_to_single_coord_locked"),
    }
)


def _collect_target_attrs(target: ast.AST, attr_name: str) -> list[ast.Attribute]:
    if isinstance(target, ast.Attribute) and target.attr == attr_name:
        return [target]
    if isinstance(target, (ast.Tuple, ast.List)):
        found: list[ast.Attribute] = []
        for elt in target.elts:
            found.extend(_collect_target_attrs(elt, attr_name))
        return found
    return []


def _with_acquires_config_lock(node: ast.AsyncWith) -> bool:
    return any(
        isinstance(item.context_expr, ast.Attribute)
        and item.context_expr.attr == "config_lock"
        for item in node.items
    )


def _find_unlocked_update_calls(func: ast.AsyncFunctionDef) -> list[int]:
    bad_lines: list[int] = []

    def _walk(node: ast.AST, in_lock: bool) -> None:
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and node is not func
        ):
            return
        if isinstance(node, ast.AsyncWith):
            next_lock = in_lock or _with_acquires_config_lock(node)
            for child in node.body:
                _walk(child, next_lock)
            return
        if (
            not in_lock
            and isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "update_device_config"
        ):
            bad_lines.append(node.lineno)
        for child in ast.iter_child_nodes(node):
            _walk(child, in_lock)

    for stmt in func.body:
        _walk(stmt, False)
    return bad_lines


def _inspect_single_owner_module(
    short_rel: str,
    tree: ast.AST,
    failures: list[str],
) -> None:
    def _inspect(node: ast.AST, func_name: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            cur_fn = node.name
            if (
                isinstance(node, ast.AsyncFunctionDef)
                and short_rel != "coordinator/core.py"
                and (short_rel, cur_fn) not in _ALLOWED_LOCKED_CONFIG_HELPERS
            ):
                failures.extend(
                    f"[SINGLE OWNER] custom_components/latter/{short_rel}:{lineno} "
                    f"({cur_fn}) calls update_device_config() outside async with *.config_lock"
                    for lineno in _find_unlocked_update_calls(node)
                )
            for child in ast.iter_child_nodes(node):
                _inspect(child, cur_fn)
            return

        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                failures.extend(
                    f"[SINGLE OWNER] custom_components/latter/{short_rel}:{attr.lineno} "
                    f"({func_name}) writes active_speaker directly"
                    for attr in _collect_target_attrs(tgt, "active_speaker")
                    if (short_rel, func_name) not in _ALLOWED_SPEAKER_WRITERS
                )
        elif isinstance(node, ast.AnnAssign):
            failures.extend(
                f"[SINGLE OWNER] custom_components/latter/{short_rel}:{attr.lineno} "
                f"({func_name}) writes active_speaker directly"
                for attr in _collect_target_attrs(node.target, "active_speaker")
                if (short_rel, func_name) not in _ALLOWED_SPEAKER_WRITERS
            )
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "async_update_subentry"
            and (short_rel, func_name) not in _ALLOWED_SUBENTRY_WRITERS
        ):
            failures.append(
                f"[SINGLE OWNER] custom_components/latter/{short_rel}:{node.lineno} "
                f"({func_name}) calls async_update_subentry() outside single owner"
            )

        for child in ast.iter_child_nodes(node):
            _inspect(child, func_name)

    _inspect(tree, "<module>")


def _check_global_store_and_single_owners(
    parsed_trees: dict[str, ast.Module],
    failures: list[str],
) -> None:
    """Enforce single-owner state/storage writers and locked async config updates."""
    for rel, tree in sorted(parsed_trees.items()):
        short_rel = rel.removeprefix("custom_components/latter/")
        _inspect_single_owner_module(short_rel, tree, failures)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                chain = call_attr_chain(node.func)
                if (
                    node.func.attr == "async_save"
                    and "global_store" in chain
                    and rel != "custom_components/latter/hub_registry.py"
                ):
                    failures.append(
                        f"[GLOBAL CONFIG SAVE] {rel}:{node.lineno} calls {chain}() directly "
                        "(must route through async_save_global_config() under get_system_config_lock())"
                    )
                if (
                    rel == "custom_components/latter/hub_registry.py"
                    and node.func.attr == "async_save"
                    and chain == "self.store.async_save"
                ):
                    failures.append(
                        f"[GLOBAL CONFIG SAVE] {rel}:{node.lineno} calls self.store.async_save() directly "
                        "(must route through async_save_global_config())"
                    )


def check_ast_and_runtime_invariants(
    root: Path,
    parsed_trees: dict[str, ast.Module],
    all_latter_py: list[Path],
    exception_keys: set[str],
    failures: list[str],
) -> None:
    """Run all AST security, bound-identity, service/RPC, redaction, and Zero-WAN checks."""
    latter_dir = root / "custom_components" / "latter"
    id_tree = parsed_trees.get("custom_components/latter/identity.py")
    has_esphome_service_helper = id_tree is not None and any(
        isinstance(n, ast.FunctionDef) and n.name == "esphome_service"
        for n in id_tree.body
    )
    if not has_esphome_service_helper:
        failures.append(
            "[NO UNBOUND SERVICE] custom_components/latter/identity.py must define "
            "esphome_service()"
        )

    for rel, tree in sorted(parsed_trees.items()):
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                exc_t = node.type
                if isinstance(exc_t, ast.Name) and exc_t.id in {
                    "ImportError",
                    "ModuleNotFoundError",
                }:
                    failures.append(
                        f"[DAG NO SHIMS] {rel}:{node.lineno} contains forbidden "
                        f"try/except {exc_t.id} compatibility shim"
                    )
            elif isinstance(node, ast.Call):
                _check_call_node(rel, node, exception_keys, failures)

    _check_no_dead_private_aliases(parsed_trees, failures)
    _check_hass_data_and_entity_naming(parsed_trees, failures)
    _check_area_sync_and_verbs(latter_dir, parsed_trees, failures)
    _check_diagnostics_redaction(parsed_trees, failures)
    _check_backup_system_key_parity(parsed_trees, failures)
    _check_studio_entity_cleaners(parsed_trees, failures)
    _check_global_store_and_single_owners(parsed_trees, failures)
    _check_services_and_rpc_split(latter_dir, parsed_trees, failures)
    _check_rpc_field_parity(latter_dir, parsed_trees, failures)
    _check_outbound_device_action_payloads(latter_dir, parsed_trees, failures)
    _check_ffmpeg_whitelist_and_unauth_views(parsed_trees, failures)
    _check_presence_unrecorded_attrs(parsed_trees, failures)
    _check_ble_hotpath_and_yaml_rev(latter_dir, parsed_trees, failures)
    _check_http_and_runtime_sources(root, latter_dir, all_latter_py, failures)
