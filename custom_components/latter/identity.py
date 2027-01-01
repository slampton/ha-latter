"""Canonical ESPHome device identity, hardware traits, and unbound device discovery."""

from __future__ import annotations

import base64
from collections.abc import Iterable, Mapping
import re
from typing import Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)

from .const import (
    CONF_ESPHOME_DEVICE_ID,
    CONF_IGNORED_DISCOVERED_DEVICES,
    DEFAULT_DISPLAY_SHAPE,
    DOMAIN,
    SUBENTRY_DEVICE,
    normalize_device_slug,
)
from .hub_registry import get_domain_data, peek_domain_data, peek_global_config

_DEFAULT_DISPLAY_DIM: Final = 480
_DEFAULT_ALIGNED_DIM: Final = 480
_MIN_VIDEO_DIM: Final = 64
_MACROBLOCK_ALIGN: Final = 16
_MAX_VIDEO_FPS_CAP: Final = 15
_MAC_HEX_LEN: Final = 12

# Directed Espressif 4-MAC factory block offsets (`STA=+0, SoftAP=+1, BT=+2`):
# `bt_mac - dev_mac in (0, 1, 2)` — never `-2`, preventing consecutive-board reel collisions.
ESPRESSIF_BT_FROM_DEV_OFFSETS: Final[tuple[int, ...]] = (0, 1, 2)
_MAC_TOKEN_RE: Final = re.compile(
    r"(?<![0-9a-fA-F])((?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}|[0-9a-fA-F]{12})(?![0-9a-fA-F])"
)

# ---------------------------------------------------------------------------
# Registry Iteration, Canonical MAC Extraction & Bound Identity Helpers
# ---------------------------------------------------------------------------


def iter_devices(dev_reg: dr.DeviceRegistry) -> Iterable[dr.DeviceEntry]:
    """Iterate active `DeviceEntry` objects in the Home Assistant `DeviceRegistry`."""
    return dev_reg.devices


def mac_to_int(mac_str: str) -> int | None:
    """Convert a 12-hex-char MAC address into a 48-bit integer, or `None` if malformed."""
    clean = str(mac_str or "").strip().lower().replace(":", "").replace("-", "").replace("_", "")
    if len(clean) != _MAC_HEX_LEN:
        return None
    try:
        return int(clean, 16)
    except ValueError:
        return None


def int_to_mac(mac_int: int) -> str:
    """Format a 48-bit integer as an uppercase colon-delimited MAC string."""
    hex_str = f"{mac_int:012X}"
    return ":".join(hex_str[i : i + 2] for i in range(0, _MAC_HEX_LEN, 2))


def extract_macs_from_text(raw: str | None) -> set[str]:
    """Extract all formatted lowercase colon-delimited MAC tokens embedded in `raw`."""
    if not raw:
        return set()
    return {
        dr.format_mac(tok)
        for match in _MAC_TOKEN_RE.finditer(str(raw))
        if (tok := match.group(1))
    }


def device_mac_candidates(dev: dr.DeviceEntry) -> list[tuple[str, int]]:
    """Return ordered `(formatted_mac, mac_int)` pairs from `dev.connections` and `dev.identifiers`."""
    seen: set[int] = set()
    out: list[tuple[str, int]] = []
    for _kind, raw_val in (*dev.connections, *dev.identifiers):
        if not raw_val:
            continue
        raw_str = str(raw_val).strip()
        direct_int = mac_to_int(raw_str)
        if direct_int is not None:
            if direct_int not in seen:
                seen.add(direct_int)
                out.append((dr.format_mac(raw_str), direct_int))
            continue
        for formatted in sorted(extract_macs_from_text(raw_str)):
            tok_int = mac_to_int(formatted)
            if tok_int is not None and tok_int not in seen:
                seen.add(tok_int)
                out.append((formatted, tok_int))
    return out


def extract_device_or_entry_macs(
    dev: dr.DeviceEntry | None,
    ent: er.RegistryEntry | None = None,
) -> set[str]:
    """Extract all formatted lowercase MACs from a `DeviceEntry` and/or `RegistryEntry.unique_id`."""
    macs: set[str] = set()
    if dev is not None:
        macs.update(mac_str for mac_str, _m_int in device_mac_candidates(dev))
    if ent is not None and ent.unique_id:
        macs.update(extract_macs_from_text(str(ent.unique_id)))
    return macs


def match_device_by_bt_mac(
    devices: Iterable[dr.DeviceEntry],
    bt_source: str,
    bt_int: int | None = None,
) -> dr.DeviceEntry | None:
    """Match a BLE source MAC to a `DeviceEntry`: exact match first (stopping immediately), else directed `bt - dev in (1, 2)`."""
    src_low = str(bt_source or "").strip().lower()
    eff_bt_int = bt_int if bt_int is not None else mac_to_int(src_low)
    device_list = list(devices)

    for dev in device_list:
        for _conn_type, conn_val in (*dev.connections, *dev.identifiers):
            val_low = str(conn_val or "").strip().lower()
            if val_low and val_low == src_low:
                return dev
        if eff_bt_int is not None:
            for _mac_str, cand_int in device_mac_candidates(dev):
                if cand_int == eff_bt_int:
                    return dev

    if eff_bt_int is None:
        return None

    for dev in device_list:
        for _mac_str, cand_int in device_mac_candidates(dev):
            if (eff_bt_int - cand_int) in (1, 2):
                return dev
    return None


def device_mac(dev: dr.DeviceEntry) -> str:
    """Return the ESPHome device's network MAC connection, formatted, or `''`."""
    for ctype, cval in dev.connections:
        if ctype == dr.CONNECTION_NETWORK_MAC and cval:
            return str(dr.format_mac(str(cval)))
    return ""


def device_unique_id(dev: dr.DeviceEntry) -> str:
    """Return the subentry `unique_id` for an ESPHome device: its MAC, else its device ID."""
    mac = device_mac(dev)
    return f"{DOMAIN}_{mac}" if mac else f"{DOMAIN}_{dev.id}"


def ble_unique_id(slug: str) -> str:
    """Return the subentry `unique_id` for a Studio-adopted BLE tag (no ESPHome device)."""
    return f"{DOMAIN}_ble_{slug}"


def device_title(dev: dr.DeviceEntry) -> str:
    """Return the friendly name of the bound ESPHome device."""
    return str(dev.name_by_user or dev.name or dev.id).strip()


def bound_elsewhere(
    entry: ConfigEntry[Any],
    dev: dr.DeviceEntry,
    target_uid: str,
    skip_subentry_id: str = "",
) -> bool:
    """Return True if another Device subentry already binds this ESPHome device."""
    for sub in entry.subentries.values():
        if sub.subentry_id == skip_subentry_id:
            continue
        if (
            sub.unique_id == target_uid
            or sub.data.get(CONF_ESPHOME_DEVICE_ID) == dev.id
        ):
            return True
    return False


# ---------------------------------------------------------------------------
# Hardware Manifest Traits
# ---------------------------------------------------------------------------


def manifest_flag(manifest: Mapping[str, Any], key: str) -> int | None:
    """Return an integer hardware-manifest trait, or `None` when missing or malformed."""
    if key not in manifest:
        return None
    raw = manifest[key]
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def manifest_is_roaming(manifest: Mapping[str, Any]) -> bool:
    """Return True for roaming hardware: `stationary == 0`, or `wearable == 1`."""
    return (
        manifest_flag(manifest, "stationary") == 0
        or manifest_flag(manifest, "wearable") == 1
    )


def manifest_is_wearable(manifest: Mapping[str, Any]) -> bool:
    """Return True only when the manifest reports `wearable == 1`."""
    return manifest_flag(manifest, "wearable") == 1


def manifest_has_imu(manifest: Mapping[str, Any]) -> bool:
    """Return True when the hardware exposes an active motion IMU (non-stationary `imu == 1`)."""
    if not manifest:
        return True
    return (
        manifest_flag(manifest, "imu") == 1
        and manifest_flag(manifest, "stationary") != 1
    )


def manifest_has_battery(manifest: Mapping[str, Any]) -> bool:
    """Return True when the hardware has a rechargeable battery (`battery == 1` or pre-hello)."""
    if not manifest:
        return True
    return manifest_flag(manifest, "battery") == 1


def manifest_is_round(manifest: Mapping[str, Any]) -> bool:
    """Return True when the hardware display shape is circular."""
    return str(manifest.get("shape") or DEFAULT_DISPLAY_SHAPE).strip().lower() == "circle"


def manifest_video_caps(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Parse hardware manifest `video` capabilities with conservative defaults."""
    if "video" in manifest and manifest.get("video") is None:
        return {"hw_jpeg": False, "max_w": 0, "max_h": 0, "max_fps": 0, "grid_fps": 0}
    has_batt = manifest_has_battery(manifest)

    raw_video = manifest.get("video")
    default_w = int(manifest.get("w") or _DEFAULT_DISPLAY_DIM) & ~15
    default_h = int(manifest.get("h") or _DEFAULT_DISPLAY_DIM) & ~15
    if isinstance(raw_video, Mapping):
        hw_jpeg = bool(int(raw_video.get("hw_jpeg") or 0))
        raw_max_w = raw_video.get("max_w")
        raw_max_h = raw_video.get("max_h")
        max_w = int(raw_max_w) if raw_max_w is not None else default_w
        max_h = int(raw_max_h) if raw_max_h is not None else default_h
        max_fps = int(
            raw_video.get("max_fps") or ((10 if has_batt else 15) if hw_jpeg else 5)
        )
        grid_fps = int(
            raw_video.get("grid_fps") or ((5 if has_batt else 8) if hw_jpeg else 2)
        )
    else:
        hw_jpeg = False
        max_w = default_w
        max_h = default_h
        max_fps = 5
        grid_fps = 2

    max_w = (
        max(_MIN_VIDEO_DIM, (max_w // _MACROBLOCK_ALIGN) * _MACROBLOCK_ALIGN)
        if max_w > 0
        else _DEFAULT_ALIGNED_DIM
    )
    max_h = (
        max(_MIN_VIDEO_DIM, (max_h // _MACROBLOCK_ALIGN) * _MACROBLOCK_ALIGN)
        if max_h > 0
        else _DEFAULT_ALIGNED_DIM
    )

    return {
        "hw_jpeg": hw_jpeg,
        "max_w": max_w,
        "max_h": max_h,
        "max_fps": max(1, min(_MAX_VIDEO_FPS_CAP, max_fps)),
        "grid_fps": max(1, min(_MAX_VIDEO_FPS_CAP, grid_fps)),
    }


def manifest_supports_hw_jpeg(manifest: Mapping[str, Any]) -> bool:
    """Return True when the hardware manifest reports a hardware JPEG decoder."""
    return bool(manifest_video_caps(manifest)["hw_jpeg"])


# ---------------------------------------------------------------------------
# Bound ESPHome Device Identity & Service Resolution
# ---------------------------------------------------------------------------

LATTER_CONTRACT_ACTION_SUFFIXES: Final[tuple[str, ...]] = (
    "_latter_push_v1",
    "_latter_set_slots",
    "_latter_ping",
    "_latter_device_command",
)
_LATTER_PROJECT_PREFIX: Final = "latter."
_LATTER_SW_PROJECT_RE: Final = re.compile(r"(?:^|[\s(/_-])latter\.[a-z0-9_-]+")


def _esphome_entry_for_device(
    hass: HomeAssistant, device: dr.DeviceEntry
) -> ConfigEntry[Any] | None:
    """Return the ESPHome config entry that owns `device`, or `None` if it isn't an ESPHome device."""
    ce_id = getattr(device, "config_entry_id", None)
    if not ce_id:
        return None
    ce = hass.config_entries.async_get_entry(str(ce_id))
    return ce if ce is not None and ce.domain == "esphome" else None


def esphome_config_entry_for_device(
    hass: HomeAssistant, device_or_id: dr.DeviceEntry | str | None
) -> ConfigEntry[Any] | None:
    """Return the bound ESPHome `ConfigEntry` owning `device_or_id`, or `None`."""
    dev = get_bound_esphome_device(hass, device_or_id)
    if dev is None:
        return None
    return _esphome_entry_for_device(hass, dev)


def resolve_esphome_noise_psk(
    hass: HomeAssistant, device_or_id: dr.DeviceEntry | str | None
) -> bytes | None:
    """Return the 32-byte non-zero ESPHome Noise PSK for `device_or_id`, or `None`."""
    ce = esphome_config_entry_for_device(hass, device_or_id)
    if ce is None:
        return None
    raw_psk = ce.data.get("noise_psk")
    if not isinstance(raw_psk, str) or not raw_psk.strip():
        return None
    try:
        decoded = base64.b64decode(raw_psk.strip(), validate=True)
    except (ValueError, TypeError):
        return None
    if len(decoded) != 32 or not any(decoded):
        return None
    return decoded


def is_esphome_device(hass: HomeAssistant, device: dr.DeviceEntry) -> bool:
    """Return True if `device` belongs to an ESPHome config entry."""
    return _esphome_entry_for_device(hass, device) is not None


def get_bound_esphome_device(
    hass: HomeAssistant, device_or_id: dr.DeviceEntry | str | None
) -> dr.DeviceEntry | None:
    """Return the ESPHome `DeviceEntry` for an ESPHome device ID, or follow `via_device_id`."""
    dev_reg = dr.async_get(hass)
    if isinstance(device_or_id, dr.DeviceEntry):
        dev: dr.DeviceEntry | None = device_or_id
    elif isinstance(device_or_id, str) and device_or_id.strip():
        got = dev_reg.async_get(device_or_id.strip())
        dev = got if isinstance(got, dr.DeviceEntry) else None
    else:
        return None
    if dev is None:
        return None
    if (
        any(ident[0] == DOMAIN for ident in dev.identifiers)
        and not is_esphome_device(hass, dev)
        and dev.via_device_id
    ):
        via = dev_reg.async_get(dev.via_device_id)
        return via if isinstance(via, dr.DeviceEntry) else None
    return dev


def esphome_node_name(
    hass: HomeAssistant, device_or_id: dr.DeviceEntry | str | None
) -> str:
    """Return the ESPHome node name (`device_name` of its ESPHome config entry), normalized."""
    dev = get_bound_esphome_device(hass, device_or_id)
    if dev is None:
        return ""
    ce = _esphome_entry_for_device(hass, dev)
    if ce is None:
        return ""
    node = str(ce.data.get("device_name") or "").strip()
    return normalize_device_slug(node) if node else ""


def device_entities(
    hass: HomeAssistant,
    device_or_id: dr.DeviceEntry | str | None,
    domain: str | None = None,
    include_disabled: bool = False,
) -> list[er.RegistryEntry]:
    """Return all entity registry entries belonging to the bound ESPHome device."""
    dev = get_bound_esphome_device(hass, device_or_id)
    if dev is None:
        return []
    entries = [
        e
        for e in er.async_entries_for_device(er.async_get(hass), dev.id)
        if include_disabled or not e.disabled_by
    ]
    return [e for e in entries if e.domain == domain] if domain else entries


def find_device_entity_by_suffix(
    hass: HomeAssistant,
    device_or_id: dr.DeviceEntry | str | None,
    domain: str,
    suffixes: tuple[str, ...] | list[str],
    original_names: tuple[str, ...] = (),
    unique_id_suffixes: tuple[str, ...] = (),
) -> str | None:
    """Find an enabled entity on the bound device in `domain` matching `suffixes` or `original_names`."""
    entries = device_entities(hass, device_or_id, domain=domain)
    for sfx in suffixes:
        for entry in entries:
            if not sfx or entry.entity_id.endswith(sfx):
                return str(entry.entity_id)
    for orig in original_names:
        for entry in entries:
            if (entry.original_name or "") == orig:
                return str(entry.entity_id)
    for uid_sfx in unique_id_suffixes:
        for entry in entries:
            if uid_sfx and (entry.unique_id or "").endswith(uid_sfx):
                return str(entry.entity_id)
    return None


def _esphome_project_name_for_device(
    hass: HomeAssistant, device: dr.DeviceEntry
) -> str:
    ce = _esphome_entry_for_device(hass, device)
    if ce is None:
        return ""
    runtime_data = getattr(ce, "runtime_data", None)
    dev_info = getattr(runtime_data, "device_info", None)
    return str(getattr(dev_info, "project_name", "") or "").strip().lower()


def is_latter_compatible_esphome_device(
    hass: HomeAssistant, device: dr.DeviceEntry
) -> bool:
    """Return True ONLY if the ESPHome device exposes Latter contract services, a `device_hello` manifest, or `latter.*` project signature."""
    node = esphome_node_name(hass, device)
    if node:
        esphome_services = hass.services.async_services_for_domain("esphome")
        if any(
            f"{node}{sfx}" in esphome_services
            for sfx in LATTER_CONTRACT_ACTION_SUFFIXES
        ):
            return True

    if peek_unbound_hello_manifest(hass, device.id):
        return True

    if _esphome_project_name_for_device(hass, device).startswith(_LATTER_PROJECT_PREFIX):
        return True

    sw_ver = str(device.sw_version or "").strip().lower()
    return bool(_LATTER_SW_PROJECT_RE.search(sw_ver))


def find_esphome_device_by_mac(
    hass: HomeAssistant, mac: str | None
) -> dr.DeviceEntry | None:
    """Return the ESPHome device whose network MAC connection equals `mac` exactly, or `None`."""
    if not mac:
        return None
    target = (dr.CONNECTION_NETWORK_MAC, dr.format_mac(mac))
    dev_reg = dr.async_get(hass)
    for ce in hass.config_entries.async_entries("esphome"):
        for dev in dr.async_entries_for_config_entry(dev_reg, ce.entry_id):
            if target in dev.connections:
                return dev
    return None


def resolve_bound_esphome_device_id(
    hass: HomeAssistant, esphome_device_id: str | None, mac: str | None
) -> str | None:
    """Resolve a Device's ESPHome device: stored device ID, else stored MAC."""
    dev = get_bound_esphome_device(hass, esphome_device_id)
    if dev is None:
        dev = find_esphome_device_by_mac(hass, mac)
    return dev.id if dev is not None else None


def esphome_service(
    hass: HomeAssistant,
    device_or_id: dr.DeviceEntry | str | None,
    action: str,
) -> str | None:
    """Resolve the registered `esphome.<node>_<action>` service name for a bound device, or `None`."""
    node = esphome_node_name(hass, device_or_id)
    if not node:
        return None
    svc = f"{node}_{action}"
    return svc if hass.services.has_service("esphome", svc) else None


def is_valid_hardware_manifest(manifest: Any) -> bool:
    """Return True when `manifest` is a mapping carrying display dimensions, `core_rev`, or `proto_rev`."""
    return isinstance(manifest, Mapping) and (
        ("w" in manifest and "h" in manifest)
        or "core_rev" in manifest
        or "proto_rev" in manifest
    )


def normalize_hardware_manifest(manifest: Any) -> dict[str, Any]:
    """Return a shallow dict copy of `manifest` when valid, else `{}`."""
    return dict(manifest) if is_valid_hardware_manifest(manifest) else {}


_MAX_UNBOUND_HELLO_CACHE: Final = 32


def cache_unbound_hello_manifest(
    hass: HomeAssistant,
    dev_id: str | None,
    manifest: Mapping[str, Any] | None,
) -> bool:
    """Store a normalized `device_hello` manifest for an unbound ESPHome device (LRU cap 32).

    Returns True when the stored manifest was newly added or changed.
    """
    clean_id = str(dev_id or "").strip()
    norm = normalize_hardware_manifest(manifest)
    if not clean_id or not norm:
        return False
    domain_data = get_domain_data(hass)
    cache = domain_data.unbound_hello_manifests
    prev = cache.pop(clean_id, None)
    cache[clean_id] = norm
    domain_data.unbound_ping_last_mono.pop(clean_id, None)
    while len(cache) > _MAX_UNBOUND_HELLO_CACHE:
        cache.pop(next(iter(cache)), None)
    return prev != norm


def peek_unbound_hello_manifest(
    hass: HomeAssistant,
    device_or_id: dr.DeviceEntry | str | None,
) -> dict[str, Any]:
    """Return a cached `device_hello` hardware manifest captured from `esphome.latter_rpc` before onboarding."""
    dev = get_bound_esphome_device(hass, device_or_id)
    dev_id = dev.id if dev is not None else (
        device_or_id.strip() if isinstance(device_or_id, str) else ""
    )
    if not dev_id:
        return {}
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return {}
    cached = domain_data.unbound_hello_manifests.get(dev_id)
    return normalize_hardware_manifest(cached) if cached else {}


# ---------------------------------------------------------------------------
# Unbound Latter ESPHome Discovery Queries
# ---------------------------------------------------------------------------


def get_ignored_discovered_device_ids(hass: HomeAssistant) -> set[str]:
    """Return the set of `esphome_device_id` values marked ignored in System config."""
    raw_list = peek_global_config(hass).get(CONF_IGNORED_DISCOVERED_DEVICES)
    if not isinstance(raw_list, (list, tuple)):
        return set()
    return {str(x).strip() for x in raw_list if str(x or "").strip()}


def iter_unbound_latter_devices(
    hass: HomeAssistant, *, only_ignored: bool = False
) -> list[dr.DeviceEntry]:
    """Return unbound Latter-compatible ESPHome `DeviceEntry` objects sorted deterministically by name."""
    configured_ids: set[str] = set()
    configured_uids: set[str] = set()
    for entry in hass.config_entries.async_entries(DOMAIN):
        for sub in entry.subentries.values():
            if sub.subentry_type != SUBENTRY_DEVICE:
                continue
            dev_id = str(sub.data.get(CONF_ESPHOME_DEVICE_ID) or "")
            if dev_id:
                configured_ids.add(dev_id)
            if sub.unique_id:
                configured_uids.add(str(sub.unique_id))

    ignored_ids = get_ignored_discovered_device_ids(hass)
    candidates = [
        dev
        for dev in iter_devices(dr.async_get(hass))
        if dev.id not in configured_ids
        and device_unique_id(dev) not in configured_uids
        and ((dev.id in ignored_ids) if only_ignored else (dev.id not in ignored_ids))
        and is_esphome_device(hass, dev)
        and is_latter_compatible_esphome_device(hass, dev)
    ]
    candidates.sort(key=lambda d: str(d.name_by_user or d.name or d.id).lower())
    return candidates
