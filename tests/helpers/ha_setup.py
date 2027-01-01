"""Real Home Assistant 2026.11+ registry, config-entry, entity, and service test helpers."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable, Iterable, Mapping
import json
from types import MappingProxyType, SimpleNamespace
from typing import Any

from homeassistant.components import frontend, network as ha_network
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_platform,
    entity_registry as er,
    floor_registry as fr,
)
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util import slugify

from custom_components.latter.const import (
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    DOMAIN,
    STORAGE_KEY_PREFIX,
    STORAGE_VERSION,
    STUDIO_REV,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.protocol_policy import wrap_pin_code
from tests.helpers.paths import (
    FRONTEND_DIR,
    FRONTEND_SRC,
    LATTER_DIR,
    NODE_BIN,
    REPO_ROOT,
    TEST_CORE_REV,
    run_studio_node_esm,
)
from tests.helpers.service_mocks import (
    RecordedServiceCall,
    get_service_calls,
    install_service_call_recorder,
    mock_service,
    register_common_target_services,
)

TEST_NOISE_PSK = bytes(range(1, 33))
TEST_NOISE_PSK_B64 = base64.b64encode(TEST_NOISE_PSK).decode("ascii")

_STATIC_PATHS_KEY = "_latter_test_static_paths"


def __getattr_unused__() -> tuple[Any, ...]:
    return (
        FRONTEND_DIR,
        FRONTEND_SRC,
        LATTER_DIR,
        NODE_BIN,
        REPO_ROOT,
        TEST_CORE_REV,
        RecordedServiceCall,
        get_service_calls,
        run_studio_node_esm,
    )


def make_subentry_dict(
    data: Mapping[str, Any],
    *,
    subentry_type: str = SUBENTRY_DEVICE,
    title: str = "Pocket Assistant",
    unique_id: str | None = None,
    subentry_id: str | None = None,
) -> dict[str, Any]:
    """Build a `ConfigSubentryDataWithId` dictionary suitable for `MockConfigEntry(subentries_data=[...])`."""
    item: dict[str, Any] = {
        "data": dict(data),
        "subentry_type": subentry_type,
        "title": title,
        "unique_id": unique_id,
    }
    if subentry_id:
        item["subentry_id"] = subentry_id
    return item


def make_subentry(
    data: Mapping[str, Any],
    *,
    subentry_type: str = SUBENTRY_DEVICE,
    title: str = "Pocket Assistant",
    unique_id: str | None = None,
    subentry_id: str | None = None,
) -> ConfigSubentry:
    """Build a real `ConfigSubentry` suitable for `hass.config_entries.async_add_subentry(entry, sub)`."""
    kwargs: dict[str, Any] = {}
    if subentry_id:
        kwargs["subentry_id"] = subentry_id
    return ConfigSubentry(
        data=MappingProxyType(dict(data)),
        subentry_type=subentry_type,
        title=title,
        unique_id=unique_id,
        **kwargs,
    )


def add_mock_entry(
    hass: HomeAssistant,
    *,
    domain: str = DOMAIN,
    title: str = "Latter",
    data: Mapping[str, Any] | None = None,
    options: Mapping[str, Any] | None = None,
    entry_id: str | None = None,
    unique_id: str | None = None,
    subentries_data: Iterable[Mapping[str, Any] | ConfigSubentry] | None = None,
    version: int = 1,
    source: str = "user",
) -> Any:
    """Create a `MockConfigEntry`, normalize `subentries_data`, add it to `hass`, and return it."""
    from unittest.mock import AsyncMock

    from pytest_homeassistant.common import (
        MockConfigEntry,
        MockModule,
        mock_integration,
    )

    mocked_domains: set[str] = hass.data.setdefault("_latter_test_mocked_domains", set())
    if domain != DOMAIN and domain not in mocked_domains and domain not in hass.config.components:
        mock_integration(
            hass,
            MockModule(
                domain,
                async_setup_entry=AsyncMock(return_value=True),
                async_unload_entry=AsyncMock(return_value=True),
            ),
        )
        mocked_domains.add(domain)

    normalized_subs: list[dict[str, Any]] = []
    for raw_sub in subentries_data or ():
        if isinstance(raw_sub, ConfigSubentry):
            normalized_subs.append(
                make_subentry_dict(
                    raw_sub.data,
                    subentry_type=raw_sub.subentry_type,
                    title=raw_sub.title,
                    unique_id=raw_sub.unique_id,
                    subentry_id=raw_sub.subentry_id,
                )
            )
        else:
            normalized_subs.append(dict(raw_sub))

    kwargs: dict[str, Any] = {
        "domain": domain,
        "title": title,
        "data": dict(data or {}),
        "options": dict(options or {}),
        "unique_id": unique_id,
        "version": version,
        "source": source,
        "subentries_data": normalized_subs,
    }
    if entry_id is not None:
        kwargs["entry_id"] = entry_id
    entry = MockConfigEntry(**kwargs)
    entry.add_to_hass(hass)
    return entry


def ensure_floor(
    hass: HomeAssistant,
    name: str,
    *,
    floor_id: str | None = None,
    level: int | None = None,
    icon: str | None = None,
) -> fr.FloorEntry:
    """Ensure a Floor exists in real `FloorRegistry` with exact `(floor_id, name)`."""
    floor_reg = fr.async_get(hass)
    target_id = floor_id or slugify(name)
    existing = floor_reg.async_get_floor(target_id)
    if existing is None:
        existing = floor_reg.async_get_floor_by_name(name)
    if existing is not None:
        updates: dict[str, Any] = {}
        if existing.name != name:
            updates["name"] = name
        if level is not None and existing.level != level:
            updates["level"] = level
        if icon is not None and existing.icon != icon:
            updates["icon"] = icon
        if updates:
            existing = floor_reg.async_update(existing.floor_id, **updates)
        return existing

    seed_name = target_id if (floor_id and slugify(name) != floor_id) else name
    created = floor_reg.async_create(seed_name, level=level, icon=icon)
    if created.name != name:
        created = floor_reg.async_update(created.floor_id, name=name)
    return created


def ensure_area(
    hass: HomeAssistant,
    name: str,
    *,
    area_id: str | None = None,
    floor_id: str | None = None,
    icon: str | None = None,
    aliases: set[str] | None = None,
) -> ar.AreaEntry:
    """Ensure an Area exists in real `AreaRegistry` with exact `(id, name)`."""
    area_reg = ar.async_get(hass)
    target_id = area_id or slugify(name)
    existing = area_reg.async_get_area(target_id)
    if existing is None and area_id is None:
        existing = area_reg.async_get_area_by_name(name)
    if existing is not None:
        updates: dict[str, Any] = {}
        if existing.name != name:
            updates["name"] = name
        if floor_id is not None and existing.floor_id != floor_id:
            updates["floor_id"] = floor_id
        if icon is not None and existing.icon != icon:
            updates["icon"] = icon
        if aliases is not None:
            updates["aliases"] = aliases
        if updates:
            existing = area_reg.async_update(existing.id, **updates)
        return existing

    seed_name = target_id if (area_id and slugify(name) != area_id) else name
    created = area_reg.async_create(seed_name, floor_id=floor_id, icon=icon, aliases=aliases)
    if created.name != name:
        created = area_reg.async_update(created.id, name=name)
    return created


def _ensure_entry_for_id(hass: HomeAssistant, config_entry_id: str, domain: str) -> ConfigEntry:
    existing = hass.config_entries.async_get_entry(config_entry_id)
    if existing is not None:
        return existing
    return add_mock_entry(
        hass,
        domain=domain,
        title=config_entry_id,
        entry_id=config_entry_id,
        data={"device_name": config_entry_id.removeprefix("esp_entry_").removeprefix("esp_")},
        version=1,
    )


def register_device(
    hass: HomeAssistant,
    *,
    config_entry_id: str,
    identifiers: set[tuple[str, str]] | None = None,
    connections: set[tuple[str, str]] | None = None,
    name: str | None = None,
    manufacturer: str | None = "Latter",
    model: str | None = None,
    sw_version: str | None = None,
    area_id: str | None = None,
    via_device: tuple[str, str] | None = None,
    via_device_id: str | None = None,
    entry_type: dr.DeviceEntryType | None = None,
    configuration_url: str | None = None,
    config_subentry_id: str | None = None,
    entry_domain: str = "esphome",
) -> dr.DeviceEntry:
    """Create or update a real `DeviceEntry` and optionally assign `area_id`."""
    _ensure_entry_for_id(hass, config_entry_id, entry_domain)
    dev_reg = dr.async_get(hass)
    resolved_via_id = via_device_id
    if resolved_via_id is None and via_device is not None:
        matched_parent = next(
            (d for d in dev_reg.devices.values() if via_device in d.identifiers),
            None,
        )
        if matched_parent is not None:
            resolved_via_id = matched_parent.id
    kwargs: dict[str, Any] = {"config_entry_id": config_entry_id}
    if identifiers is not None:
        kwargs["identifiers"] = identifiers
    if connections is not None:
        kwargs["connections"] = connections
    if name is not None:
        kwargs["name"] = name
    if manufacturer is not None:
        kwargs["manufacturer"] = manufacturer
    if model is not None:
        kwargs["model"] = model
    if sw_version is not None:
        kwargs["sw_version"] = sw_version
    if resolved_via_id is not None:
        kwargs["via_device_id"] = resolved_via_id
    if entry_type is not None:
        kwargs["entry_type"] = entry_type
    if configuration_url is not None:
        kwargs["configuration_url"] = configuration_url
    if config_subentry_id is not None:
        kwargs["config_subentry_id"] = config_subentry_id

    dev = dev_reg.async_get_or_create(**kwargs)
    if area_id is not None:
        if area_id and ar.async_get(hass).async_get_area(area_id) is None:
            ensure_area(hass, area_id.replace("_", " ").title(), area_id=area_id)
        updated = dev_reg.async_update_device(dev.id, area_id=area_id or None)
        if updated is not None:
            dev = updated
    return dev


def register_entity(
    hass: HomeAssistant,
    entity_id: str,
    *,
    platform: str = "esphome",
    unique_id: str | None = None,
    config_entry_id: str | None = None,
    config_entry: ConfigEntry | None = None,
    config_subentry_id: str | None = None,
    device_id: str | None = None,
    area_id: str | None = None,
    original_name: str | None = None,
    original_device_class: str | None = None,
    device_class: str | None = None,
    entity_category: EntityCategory | None = None,
    has_entity_name: bool = False,
    hidden_by: er.RegistryEntryHider | None = None,
    disabled_by: er.RegistryEntryDisabler | None = None,
    translation_key: str | None = None,
    unit_of_measurement: str | None = None,
    supported_features: int = 0,
    capabilities: Mapping[str, Any] | None = None,
) -> er.RegistryEntry:
    """Register an entity in real `EntityRegistry` with exact `entity_id` and optional `area_id`."""
    domain, suggested_object_id = entity_id.split(".", 1)
    resolved_ce = config_entry
    if resolved_ce is None and config_entry_id is not None:
        resolved_ce = _ensure_entry_for_id(hass, config_entry_id, platform)

    ent_reg = er.async_get(hass)
    kwargs: dict[str, Any] = {
        "suggested_object_id": suggested_object_id,
        "has_entity_name": has_entity_name,
        "supported_features": supported_features,
    }
    if resolved_ce is not None:
        kwargs["config_entry"] = resolved_ce
    if config_subentry_id is not None:
        kwargs["config_subentry_id"] = config_subentry_id
    if device_id is not None:
        kwargs["device_id"] = device_id
    if original_name is not None:
        kwargs["original_name"] = original_name
    elif area_id:
        kwargs["original_name"] = suggested_object_id.replace("_", " ").title()
    if original_device_class is not None:
        kwargs["original_device_class"] = original_device_class
    if entity_category is not None:
        kwargs["entity_category"] = entity_category
    if hidden_by is not None:
        kwargs["hidden_by"] = hidden_by
    if disabled_by is not None:
        kwargs["disabled_by"] = disabled_by
    if translation_key is not None:
        kwargs["translation_key"] = translation_key
    if unit_of_measurement is not None:
        kwargs["unit_of_measurement"] = unit_of_measurement
    if capabilities is not None:
        kwargs["capabilities"] = capabilities

    entry = ent_reg.async_get_or_create(
        domain,
        platform,
        unique_id or f"uid_{entity_id}",
        **kwargs,
    )
    updates: dict[str, Any] = {}
    if entry.entity_id != entity_id:
        updates["new_entity_id"] = entity_id
    if area_id is not None:
        if area_id and ar.async_get(hass).async_get_area(area_id) is None:
            ensure_area(hass, area_id.replace("_", " ").title(), area_id=area_id)
        updates["area_id"] = area_id or None
        if area_id and entry.device_id and not entry.name:
            updates["name"] = (
                original_name or entry.original_name or suggested_object_id.replace("_", " ").title()
            )
    if device_class is not None:
        updates["device_class"] = device_class
    if updates:
        entry = ent_reg.async_update_entity(entry.entity_id, **updates)
    return entry


def get_platform_entities(
    hass: HomeAssistant, platform_name: str, integration_domain: str = DOMAIN
) -> list[Any]:
    """Return live `Entity` instances added by `integration_domain` on `platform_name`."""
    out: list[Any] = []
    for plat in entity_platform.async_get_platforms(hass, integration_domain):
        if plat.domain == platform_name:
            out.extend(plat.entities.values())
    return out


def find_entity_instance(
    hass: HomeAssistant, platform_name: str, entity_id: str, integration_domain: str = DOMAIN
) -> Any:
    """Find a live `Entity` instance by `entity_id` on `platform_name`."""
    for ent in get_platform_entities(hass, platform_name, integration_domain):
        if ent.entity_id == entity_id:
            return ent
    raise AssertionError(f"Entity {entity_id} not found on platform {platform_name}")


def get_registered_panels(hass: HomeAssistant) -> dict[str, Any]:
    """Return registered frontend panels dict (`hass.data[frontend.DATA_PANELS]`)."""
    panels: dict[str, Any] = hass.data.get(frontend.DATA_PANELS, {})
    return panels


def get_extra_js_urls(hass: HomeAssistant) -> set[str]:
    """Return registered frontend extra module URLs (`frontend.DATA_EXTRA_MODULE_URL`)."""
    mgr = hass.data.get(frontend.DATA_EXTRA_MODULE_URL)
    if mgr is None:
        return set()
    urls = getattr(mgr, "urls", None)
    return set(urls) if urls is not None else set()


def get_static_paths(hass: HomeAssistant) -> list[Any]:
    """Return `StaticPathConfig` entries registered via `hass.http.async_register_static_paths`."""
    paths: list[Any] = hass.data.setdefault(_STATIC_PATHS_KEY, [])
    return paths


async def flush_debouncers(hass: HomeAssistant) -> None:
    """Flush pending 200ms `LatterCoordinator` notify debouncers deterministically without sleep."""
    from custom_components.latter.hub_registry import iter_coordinators

    await hass.async_block_till_done()
    fired = False
    for coord in list(iter_coordinators(hass)):
        debouncer = getattr(coord, "_notify_debouncer", None)
        if debouncer is not None and getattr(debouncer, "_execute_at_end_of_timer", False):
            timer = getattr(debouncer, "_timer_task", None)
            if timer is not None:
                timer.cancel()
            debouncer._on_debounce()
            fired = True
    if fired:
        await hass.async_block_till_done()
        for coord in list(iter_coordinators(hass)):
            debouncer = getattr(coord, "_notify_debouncer", None)
            if debouncer is not None and not getattr(debouncer, "_execute_at_end_of_timer", False):
                debouncer.async_cancel()


async def prepare_latter_dependencies(hass: HomeAssistant) -> None:
    """Ensure `http`, `frontend`, `panel_custom`, `network`, and `websocket_api` are ready on `hass`."""
    install_service_call_recorder(hass)
    register_common_target_services(hass)

    static_log = get_static_paths(hass)
    if getattr(hass, "http", None) is None:

        async def _reg_static(configs: list[Any]) -> None:
            static_log.extend(configs)

        hass.http = SimpleNamespace(  # type: ignore[assignment]
            server_port=8123,
            views=[],
            register_view=lambda v: hass.http.views.append(v),  # type: ignore[attr-defined]
            async_register_static_paths=_reg_static,
            register_redirect=lambda *_a, **_kw: None,
        )
    elif not getattr(hass.http, "_latter_static_wrapped", False):
        orig_reg_static = hass.http.async_register_static_paths

        async def _wrapped_reg_static(configs: list[Any]) -> None:
            static_log.extend(configs)
            res = orig_reg_static(configs)
            if asyncio.iscoroutine(res):
                await res

        hass.http.async_register_static_paths = _wrapped_reg_static  # type: ignore[method-assign]
        hass.http._latter_static_wrapped = True  # type: ignore[attr-defined]

    hass.config.components.add("http")

    if "frontend" not in hass.config.components:
        hass.data.setdefault(
            frontend.DATA_EXTRA_MODULE_URL,
            frontend.UrlManager(lambda *_args: None, []),
        )
        hass.data.setdefault(
            frontend.DATA_EXTRA_JS_URL_ES5,
            frontend.UrlManager(lambda *_args: None, []),
        )
        hass.data.setdefault(frontend.DATA_PANELS, {})
        hass.config.components.add("frontend")

    hass.config.components.add("panel_custom")

    if "network" not in hass.config.components:
        hass.config.components.add("network")

        async def _local_source_ip(_hass: HomeAssistant, target_ip: Any = None) -> str:
            _ = target_ip
            return str(hass.data.get("_latter_test_source_ip", "192.168.1.50"))

        ha_network.async_get_source_ip = _local_source_ip  # type: ignore[assignment]

    if "websocket_api" not in hass.config.components:
        await async_setup_component(hass, "websocket_api", {})


def build_test_manifest(
    *,
    slug: str = "pocket_assistant",
    stationary: int = 0,
    wearable: int = 0,
    w: int = 466,
    h: int = 466,
    shape: str = "circle",
    core_rev: int = TEST_CORE_REV,
    proto_rev: int = SUPPORTED_PROTOCOL_REV,
    proto_caps: int = 0x3F,
    imu: int = 1,
    battery: int | None = None,
    minor: int = 1,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a canonical `device_hello` hardware manifest dictionary (`hal_manifest.h` v1) for tests."""
    manifest: dict[str, Any] = {
        "v": 1,
        "board": f"{slug}_board",
        "w": w,
        "h": h,
        "shape": shape,
        "imu": imu,
        "battery": (1 - stationary) if battery is None else battery,
        "stationary": stationary,
        "wearable": wearable,
        "ips": 1 if shape != "circle" else 0,
        "beacon": {"major": 1, "minor": minor},
        "core_rev": core_rev,
        "proto_rev": proto_rev,
        "proto_caps": proto_caps,
    }
    if extra:
        manifest.update(extra)
    return manifest


def get_test_manifest(hass: HomeAssistant, device_id: str) -> dict[str, Any]:
    """Return the seeded `device_hello` hardware manifest dictionary for `device_id`."""
    store: dict[str, dict[str, Any]] = hass.data.get("_latter_test_manifests", {})
    return dict(store.get(device_id, {}))


async def seed_device_hello_manifest(
    hass: HomeAssistant,
    subentry_id: str,
    manifest: Mapping[str, Any],
    *,
    boot_id: str = "boot-seed-0",
) -> None:
    """Persist `hello_manifest` and `last_boot_id` into the device runtime Store prior to entry setup."""
    store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.{subentry_id}")
    payload: dict[str, Any] = {"hello_manifest": dict(manifest)}
    if boot_id:
        payload["last_boot_id"] = boot_id
    await store.async_save(payload)


class FakeEspHomeRuntimeData:
    """Minimal stand-in for ESPHome `RuntimeEntryData` availability signaling."""

    def __init__(self, *, available: bool = True) -> None:
        self.available: bool = available
        self._listeners: list[Callable[[], None]] = []

    def async_subscribe_device_updated(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)

        def _unsub() -> None:
            if cb in self._listeners:
                self._listeners.remove(cb)

        return _unsub

    def set_available(self, available: bool) -> None:
        if self.available == available:
            return
        self.available = available
        for cb in list(self._listeners):
            cb()


def set_esphome_available(hass: HomeAssistant, slug_or_device_id: str, available: bool) -> None:
    """Toggle simulated ESPHome Native API availability for a seeded test device."""
    entries = hass.config_entries.async_entries("esphome")
    target_entry = next(
        (ce for ce in entries if ce.entry_id == f"esp_entry_{slug_or_device_id}"),
        None,
    )
    if target_entry is None:
        dev_reg = dr.async_get(hass)
        dev = dev_reg.async_get(slug_or_device_id)
        if dev is not None:
            for ce_id in dev.config_entries:
                ce = hass.config_entries.async_get_entry(ce_id)
                if ce is not None and ce.domain == "esphome":
                    target_entry = ce
                    break
    if target_entry is not None and isinstance(
        getattr(target_entry, "runtime_data", None), FakeEspHomeRuntimeData
    ):
        target_entry.runtime_data.set_available(available)


def fire_latter_rpc(
    hass: HomeAssistant,
    esphome_device_id: str,
    boot_id: str,
    seq: int,
    service: str,
    data: Mapping[str, Any] | None = None,
) -> str:
    """Emit a native `esphome.latter_rpc` event frame and return the raw frame string."""
    body = json.dumps({"s": service, "d": dict(data or {})}, separators=(",", ":"))
    frame = f"{boot_id}:{seq}|{body}"
    hass.bus.async_fire(
        "esphome.latter_rpc",
        {"device_id": esphome_device_id, "p": frame},
    )
    return frame


def seed_esphome_device(
    hass: HomeAssistant,
    *,
    slug: str = "pocket_assistant",
    mac: str = "aa:bb:cc:dd:ee:01",
    name: str = "Pocket Assistant",
    area_id: str | None = "living_room",
    stationary: int = 0,
    wearable: int = 0,
    w: int = 466,
    h: int = 466,
    shape: str = "circle",
    core_rev: int = TEST_CORE_REV,
    proto_rev: int = SUPPORTED_PROTOCOL_REV,
    noise_psk: str | None = TEST_NOISE_PSK_B64,
    with_speaker: bool = True,
) -> tuple[dr.DeviceEntry, str]:
    """Create a realistic ESPHome config entry, device, entities, and Latter contract actions."""
    install_service_call_recorder(hass)
    esp_data: dict[str, Any] = {"device_name": slug}
    if noise_psk:
        esp_data["noise_psk"] = noise_psk
    esp_entry = add_mock_entry(
        hass,
        domain="esphome",
        title=name,
        data=esp_data,
        entry_id=f"esp_entry_{slug}",
        version=1,
    )
    esp_entry.runtime_data = FakeEspHomeRuntimeData(available=True)
    dev = register_device(
        hass,
        config_entry_id=esp_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
        identifiers={("esphome", mac)},
        name=name,
        manufacturer="Latter",
        model=f"{slug}-board",
        sw_version="0.9.0",
        area_id=area_id,
    )
    manifest = build_test_manifest(
        slug=slug,
        stationary=stationary,
        wearable=wearable,
        w=w,
        h=h,
        shape=shape,
        core_rev=core_rev,
        proto_rev=proto_rev,
    )
    hass.data.setdefault("_latter_test_manifests", {})[dev.id] = manifest

    restart_eid = f"button.{slug}_actions_restart_device"
    register_entity(
        hass,
        restart_eid,
        platform="esphome",
        config_entry=esp_entry,
        device_id=dev.id,
        original_name="Actions: Restart Device",
        unique_id=f"{mac.upper()}/0/button/Actions: Restart Device",
    )
    hass.states.async_set(restart_eid, "unknown")

    if with_speaker:
        spk_eid = f"media_player.{slug}_music"
        register_entity(
            hass,
            spk_eid,
            platform="esphome",
            config_entry=esp_entry,
            device_id=dev.id,
            original_name="Music",
        )
        hass.states.async_set(
            spk_eid,
            "idle",
            {"volume_level": 0.5, "friendly_name": f"{name} Speaker"},
        )

    for svc_suffix in (
        "latter_ping",
        "latter_push_v1",
        "latter_set_beacon_uuid",
        "latter_device_command",
        "latter_set_slots",
        "latter_set_music_lyrics",
        "latter_set_calendar_view",
        "latter_show_notification",
        "latter_factory_reset",
    ):
        mock_service(hass, "esphome", f"{slug}_{svc_suffix}")

    return dev, mac


def register_wifi_sensor(hass: HomeAssistant, coord: Any, state: str = "-50") -> str:
    """Register and set an ESPHome Wi-Fi signal diagnostic sensor on `coord`."""
    eid = f"sensor.{coord.device_slug}_wi_fi_signal"
    register_entity(
        hass,
        eid,
        platform="esphome",
        device_id=coord.esphome_device_id,
        config_entry_id=f"esp_entry_{coord.device_slug}",
        original_name="Wi-Fi Signal",
    )
    hass.states.async_set(eid, state)
    return eid


def update_subentry_fields(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coord: Any,
    updates: Mapping[str, Any],
) -> None:
    """Update raw subentry fields in-place on `entry` without triggering background reloads."""
    merged = {**coord.device_data, **updates}
    hass.config_entries.async_update_subentry(entry, coord.live_subentry(), data=merged)
    coord.prefs.applied_options_snapshot = coord.prefs.capture_options_snapshot()


def wrap_coord_pin(coord: Any, nonce: int, entity_id: str, action: str, pin: str) -> str:
    """Wrap `pin` under `coord.transport`'s active HKDF PIN session key."""
    return wrap_pin_code(
        coord.transport.pin_key_id,
        coord.transport.pin_key_bytes,
        nonce,
        entity_id,
        action,
        pin,
    )


async def add_device_subentry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    *,
    slug: str = "kitchen_panel",
    mac: str = "aa:bb:cc:dd:ee:02",
    name: str | None = None,
    area_id: str | None = "kitchen",
    stationary: int = 1,
    wearable: int = 0,
    w: int = 720,
    h: int = 720,
    shape: str = "square",
    with_speaker: bool = True,
    subentry_id: str | None = None,
    extra_data: Mapping[str, Any] | None = None,
    seed_manifest: bool = True,
) -> tuple[dr.DeviceEntry, Any]:
    """Seed an ESPHome device, attach a `SUBENTRY_DEVICE` to `entry`, and return `(esp_dev, coord)`."""
    title = name or slug.replace("_", " ").title()
    resolved_sub_id = subentry_id or f"sub_{slug}"
    esp_dev, norm_mac = seed_esphome_device(
        hass,
        slug=slug,
        mac=mac,
        name=title,
        area_id=area_id,
        stationary=stationary,
        wearable=wearable,
        w=w,
        h=h,
        shape=shape,
        with_speaker=with_speaker,
    )
    if seed_manifest:
        await seed_device_hello_manifest(hass, resolved_sub_id, get_test_manifest(hass, esp_dev.id))
    data: dict[str, Any] = {
        CONF_ESPHOME_DEVICE_ID: esp_dev.id,
        "mac": norm_mac,
        CONF_DEVICE_SLUG: slug,
    }
    if area_id:
        data[CONF_DEFAULT_AREA] = area_id
    if with_speaker:
        data[CONF_DEFAULT_SPEAKER] = f"media_player.{slug}_music"
    if extra_data:
        data.update(extra_data)
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            data,
            subentry_type=SUBENTRY_DEVICE,
            title=title,
            unique_id=norm_mac,
            subentry_id=resolved_sub_id,
        ),
    )
    await hass.async_block_till_done()
    await flush_debouncers(hass)
    return esp_dev, entry.runtime_data.coordinators[resolved_sub_id]


class StudioWsSession:
    """Ergonomic Studio WebSocket client wrapper for system/device commands, reads, and subscriptions."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        subentry_id: str = "",
        is_admin: bool = True,
        start_seq: int = 100,
    ) -> None:
        from tests.helpers.ble_and_ws import make_ws_connection

        self.hass = hass
        self.subentry_id = subentry_id
        self.conn = make_ws_connection(hass, is_admin=is_admin)
        self._seq = start_seq

    def next_id(self) -> int:
        self._seq += 1
        return self._seq

    async def raw(self, ws_type: str, **payload: Any) -> dict[str, Any] | None:
        from tests.helpers.ble_and_ws import call_ws

        return await call_ws(self.hass, self.conn, self.next_id(), ws_type, **payload)

    async def get_state(self, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("studio_rev", STUDIO_REV)
        if self.subentry_id and "resources" not in kwargs and "subentry_id" not in kwargs:
            kwargs["subentry_id"] = self.subentry_id
        await self.raw("latter/system/get_state", **kwargs)
        assert not self.conn.errors, f"get_state failed: {self.conn.errors}"
        return dict(self.conn.results[-1][1])

    async def subscribe(self, **kwargs: Any) -> int:
        from tests.helpers.ble_and_ws import call_ws

        kwargs.setdefault("studio_rev", STUDIO_REV)
        mid = self.next_id()
        await call_ws(self.hass, self.conn, mid, "latter/system/subscribe", **kwargs)
        assert not self.conn.errors, f"subscribe failed: {self.conn.errors}"
        return mid

    async def sys_cmd(
        self,
        command: str,
        payload: Mapping[str, Any] | None = None,
        *,
        include_subentry: bool = True,
        **extra: Any,
    ) -> dict[str, Any]:
        extra.setdefault("studio_rev", STUDIO_REV)
        if include_subentry and self.subentry_id and "subentry_id" not in extra:
            extra["subentry_id"] = self.subentry_id
        await self.raw(
            "latter/system/command",
            command=command,
            payload=dict(payload or {}),
            **extra,
        )
        assert not self.conn.errors, f"{command} failed: {self.conn.errors}"
        return dict(self.conn.results[-1][1])

    async def sys_cmd_err(
        self,
        command: str,
        payload: Mapping[str, Any] | None = None,
        *,
        include_subentry: bool = False,
        **extra: Any,
    ) -> str:
        extra.setdefault("studio_rev", STUDIO_REV)
        if include_subentry and self.subentry_id and "subentry_id" not in extra:
            extra["subentry_id"] = self.subentry_id
        await self.raw(
            "latter/system/command",
            command=command,
            payload=dict(payload or {}),
            **extra,
        )
        assert self.conn.errors, f"Expected error for {command}, got success"
        code = self.conn.errors[-1][1]
        self.conn.errors.clear()
        return code

    async def dev_cmd(
        self,
        command: str,
        payload: Mapping[str, Any] | None = None,
        *,
        subentry_id: str | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        extra.setdefault("studio_rev", STUDIO_REV)
        target_sub = self.subentry_id if subentry_id is None else subentry_id
        await self.raw(
            "latter/device/command",
            command=command,
            subentry_id=target_sub,
            payload=dict(payload or {}),
            **extra,
        )
        assert not self.conn.errors, f"{command} failed: {self.conn.errors}"
        return dict(self.conn.results[-1][1])

    async def dev_cmd_err(
        self,
        command: str,
        payload: Mapping[str, Any] | None = None,
        *,
        subentry_id: str | None = None,
        **extra: Any,
    ) -> str:
        extra.setdefault("studio_rev", STUDIO_REV)
        target_sub = self.subentry_id if subentry_id is None else subentry_id
        await self.raw(
            "latter/device/command",
            command=command,
            subentry_id=target_sub,
            payload=dict(payload or {}),
            **extra,
        )
        assert self.conn.errors, f"Expected error for {command}, got success"
        code = self.conn.errors[-1][1]
        self.conn.errors.clear()
        return code


def make_studio_ws(
    hass: HomeAssistant,
    subentry_id: str = "",
    *,
    is_admin: bool = True,
) -> StudioWsSession:
    """Create a `StudioWsSession` bound to `hass` and optional default `subentry_id`."""
    return StudioWsSession(hass, subentry_id=subentry_id, is_admin=is_admin)
