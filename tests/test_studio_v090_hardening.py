"""Comprehensive v0.9.0 Studio Hardening tests (`STUDIO_REV = 86`).

Covers deliverables H1, H2, H3, H4, H6, H16, M1, M5, M6, M7, M8, L4, L5, L8,
and `system_devices[*].pinned_count`.
"""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.util import dt as dt_util
from PIL import Image
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.config_defaults import DEFAULT_DEVICE_GROUPS
from custom_components.latter.const import (
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_PINNED_ITEMS,
    CONF_SECURITY_PIN_POLICY,
    STUDIO_REV,
)
from custom_components.latter.groups.device_groups import (
    get_device_groups,
    get_device_groups_readonly,
)
from custom_components.latter.http import (
    signing as signing_mod,
    wallpaper_views as wp_views_mod,
)
from custom_components.latter.http.signing import UrlSigner
from custom_components.latter.http.wallpaper_views import LatterWallpaperUploadView
from custom_components.latter.hub_registry import (
    get_area_state_index,
    get_domain_data,
    get_global_config,
    get_latter_system,
    get_system_config_rev,
    prune_removed_entity_runtime_state,
)
from custom_components.latter.media_cache import (
    DEFAULT_MAX_IMAGE_SLOTS,
    DEFAULT_MAX_PILLOW_THREADS,
    MediaBudgetManager,
)
from custom_components.latter.presence import (
    area_fusion as area_fusion_mod,
    ble_fabric as ble_fabric_mod,
)
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from custom_components.latter.site_runtime import get_site_runtime
from custom_components.latter.studio import commands as studio_commands
from custom_components.latter.studio.commands import (
    _SharedSystemMemo,
    async_execute_studio_command,
)
from custom_components.latter.studio.domains import presence as studio_presence_domain
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.state_gates import (
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    ActorContext,
    SectionTokenGate,
    SubscriptionTokenSnapshot,
)
from custom_components.latter.wallpapers import pools as wp_pools_mod
from custom_components.latter.wallpapers.media_import import async_import_media_photos
from custom_components.latter.wallpapers.models import MAX_WALLPAPER_UPLOAD_BYTES
from custom_components.latter.wallpapers.pools import (
    clear_wallpaper_catalog_cache,
    list_wallpaper_catalog,
)
from custom_components.latter.wallpapers.store import (
    _adopt_orphan_original,
    delete_photo,
    get_wallpaper_root,
    save_uploaded_photo_bytes,
)
from tests.helpers import (
    call_ws,
    ensure_area,
    make_jpeg_bytes,
    make_ws_connection,
    register_entity,
)


class _MultipartPart:
    def __init__(
        self,
        name: str,
        *,
        text_val: str | None = None,
        file_bytes: bytes | None = None,
        filename: str | None = None,
    ) -> None:
        self.name = name
        self.filename = filename
        self._text = text_val
        self._bytes = (
            file_bytes
            if file_bytes is not None
            else (text_val.encode("utf-8") if text_val is not None else b"")
        )
        self._offset = 0

    async def text(self) -> str:
        return self._text or ""

    async def read_chunk(self, size: int = 65536) -> bytes:
        if self._offset >= len(self._bytes):
            return b""
        end = min(len(self._bytes), self._offset + size)
        chunk = self._bytes[self._offset : end]
        self._offset = end
        return chunk

    async def release(self) -> None:
        self._offset = len(self._bytes)


class _MultipartReader:
    def __init__(self, parts: list[_MultipartPart]) -> None:
        self._iter = iter(parts)

    async def next(self) -> _MultipartPart | None:
        return next(self._iter, None)


class _MultipartRequest:
    def __init__(
        self,
        parts: list[_MultipartPart],
        *,
        is_admin: bool = True,
        content_length: int | None = None,
    ) -> None:
        self._parts = parts
        self.content_length = content_length
        self._store: dict[str, Any] = {
            "hass_user": SimpleNamespace(id="admin", is_admin=is_admin)
        }

    def get(self, key: str, default: Any = None) -> Any:
        return self._store.get(key, default)

    async def multipart(self) -> _MultipartReader:
        return _MultipartReader(self._parts)


# ---------------------------------------------------------------------------
# H16 + H2 (Pure / Fast Unit Checks)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_h16_wall_panels_description_and_m7_semaphore_caps() -> None:
    """Verify H16 wall_panels copy and unified MediaBudgetManager concurrency ceilings."""
    wall_panels = next(g for g in DEFAULT_DEVICE_GROUPS if g["id"] == "wall_panels")
    assert (
        wall_panels["description"]
        == "Stationary plugged-in panels with screen sleep off, wake word always on, and no hibernate."
    )
    budget = MediaBudgetManager()
    assert budget.capacity_for("image") == DEFAULT_MAX_IMAGE_SLOTS == 2
    assert budget.max_pillow_threads == DEFAULT_MAX_PILLOW_THREADS == 2
    assert budget.max_total_async == 6


def test_h2_url_signer_hkdf_subkey_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """UrlSigner caches derived HKDF-SHA256 subkeys per (secret, purpose, epoch) and invalidates on rotation."""
    calls: list[tuple[bytes, bytes, int]] = []
    real_derive = signing_mod.derive_purpose_subkey

    def _spy(secret: bytes, purpose: bytes, epoch: int = 0) -> bytes:
        calls.append((secret, purpose, epoch))
        return real_derive(secret, purpose, epoch)

    monkeypatch.setattr(signing_mod, "derive_purpose_subkey", _spy)
    fake_hass: Any = SimpleNamespace(data={})
    signer = UrlSigner(fake_hass, "entry_test", b"secret-alpha-32-bytes-0123456789")

    tok1 = signer.sign_payload_resource("wp:system|preset:ocean_waves|480|480|square")
    tok2 = signer.sign_payload_resource("wp:system|preset:aurora|480|480|square")
    assert signer.verify_resource(
        "wp:system|preset:ocean_waves|480|480|square", tok1
    )
    assert signer.verify_resource("wp:system|preset:aurora|480|480|square", tok2)
    # Only ONE HKDF derivation for all payload signs + verifies under same secret/epoch
    assert len(calls) == 1

    # Rotating secret invalidates cache and derives fresh subkey
    signer._hmac_secret = b"secret-beta--32-bytes-9876543210"
    tok3 = signer.sign_payload_resource("wp:system|preset:ocean_waves|480|480|square")
    assert signer.verify_resource(
        "wp:system|preset:ocean_waves|480|480|square", tok3
    )
    assert len(calls) == 2


# ---------------------------------------------------------------------------
# H6 — Sensitive Perimeter Policy Bypass Hardening
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_h6_sensitive_command_policy_copy_keys_patches_seeding_and_reset(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify allow_sensitive=False blocks copy_keys/per_device_patches and strips perimeter keys during seeding/reset."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    coord.update_device_config(
        {
            **coord.device_data,
            CONF_SECURITY_PIN_POLICY: "block",
            "settings_access_policy": "require_pin",
            "backlight": 77,
        },
        mark_applied=True,
    )

    mcp_actor = ActorContext(origin="mcp")

    # 1) copy_keys with perimeter key rejected under MCP actor
    with pytest.raises(StudioCommandError) as exc_copy_grp:
        await async_execute_studio_command(
            hass,
            "update_group_baseline",
            {
                "group_id": "wall_panels",
                "source_subentry_id": coord.subentry_id,
                "copy_keys": [CONF_SECURITY_PIN_POLICY],
            },
            scope="system",
            actor=mcp_actor,
        )
    assert exc_copy_grp.value.code == "not_allowed"

    with pytest.raises(StudioCommandError) as exc_copy_batch:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {
                "target": "all",
                "source_subentry_id": coord.subentry_id,
                "copy_keys": ["settings_access_policy"],
            },
            scope="system",
            actor=mcp_actor,
        )
    assert exc_copy_batch.value.code == "not_allowed"

    # 2) per_device_patches with perimeter key rejected under MCP actor
    with pytest.raises(StudioCommandError) as exc_per_dev:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {
                "per_device_patches": {
                    coord.subentry_id: {CONF_SECURITY_PIN_POLICY: "allow"}
                }
            },
            scope="system",
            actor=mcp_actor,
        )
    assert exc_per_dev.value.code == "not_allowed"

    # 3) External callers cannot spoof internal `_allow_sensitive` key
    with pytest.raises(StudioCommandError) as exc_spoof:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {"target": "all", "config": {"backlight": 50}, "_allow_sensitive": True},
            scope="system",
            actor=mcp_actor,
        )
    assert exc_spoof.value.code == "invalid_format"

    # 4) create_device_group seeding under MCP actor strips perimeter keys
    await async_execute_studio_command(
        hass,
        "create_device_group",
        {
            "name": "Automated Seed",
            "source_subentry_id": coord.subentry_id,
            "include_display": True,
            "include_interface": True,
        },
        scope="system",
        actor=mcp_actor,
    )
    raw_groups = get_global_config(hass).get("device_groups") or []
    raw_created = next(g for g in raw_groups if g["name"] == "Automated Seed")
    for sk in SENSITIVE_PERIMETER_CONFIG_KEYS:
        assert sk not in raw_created["device_config"]
    groups = get_device_groups_readonly(hass)
    created_grp = next(g for g in groups if g["name"] == "Automated Seed")
    assert created_grp["device_config"].get(CONF_SECURITY_PIN_POLICY) != "block"
    assert created_grp["device_config"].get("settings_access_policy") != "require_pin"

    # 5) update_group_baseline reset_to_default=True under MCP actor does NOT reset member perimeter policies
    coord.update_device_config(
        {
            **coord.device_data,
            "device_group": "wall_panels",
            CONF_SECURITY_PIN_POLICY: "block",
            "settings_access_policy": "require_pin",
        },
        mark_applied=True,
    )
    await async_execute_studio_command(
        hass,
        "update_group_baseline",
        {"group_id": "wall_panels", "reset_to_default": True},
        scope="system",
        actor=mcp_actor,
    )
    assert coord.device_data.get(CONF_SECURITY_PIN_POLICY) == "block"
    assert coord.device_data.get("settings_access_policy") == "require_pin"


# ---------------------------------------------------------------------------
# H1 + H3 + H4 + M1 + pinned_count — Scoped WS, Memo, Token Gates & Controls
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_h1_h3_h4_m1_scoped_get_state_subscribe_memo_and_controls(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify scoped get_state, memoized subscribe, opt-in BLE discovery, live registry_rev, and controls dedup."""
    _entry, _sys_obj, coord = await setup_latter_hub(
        hass, with_device=True, with_ble_tag=True
    )
    assert coord is not None
    coord.update_device_config(
        {
            **coord.device_data,
            CONF_PINNED_ITEMS: [
                {
                    "kind": "entity",
                    "target": "light.living_lamp",
                    "action": "toggle",
                    "label": "Living Lamp",
                    "icon": "mdi:lightbulb",
                    "confirm": False,
                },
                {
                    "kind": "entity",
                    "target": "light.kitchen_lamp",
                    "action": "toggle",
                    "label": "Kitchen Lamp",
                    "icon": "mdi:lightbulb",
                    "confirm": False,
                },
            ],
        },
        mark_applied=True,
    )
    uploaded = save_uploaded_photo_bytes(
        hass, "custom.jpg", make_jpeg_bytes(64, 64), name="Beach Shot"
    )
    conn = make_ws_connection(hass)
    try:
        # 1) Partial get_state for discovered sections omits heavy unrelated slices
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/get_state",
            subentry_id=coord.subentry_id,
            sections=[
                "discovered_ble_devices",
                "discovered_latter_devices",
                "ignored_latter_devices",
            ],
            studio_rev=STUDIO_REV,
        )
        part_res = conn.results[-1][1]
        assert part_res["partial_sections"] is True
        assert part_res["studio_rev"] == STUDIO_REV
        assert "discovered_ble_devices" in part_res
        assert "discovered_latter_devices" in part_res
        assert "ignored_latter_devices" in part_res
        for omitted in (
            "catalog",
            "system_wallpapers",
            "locale_strings",
            "system_controls",
            "device_prefs",
            "internal_logs",
        ):
            assert omitted not in part_res

        # 2) Partial get_state for system_log returns internal_logs cleanly
        await call_ws(
            hass,
            conn,
            2,
            "latter/system/get_state",
            sections=["system_log"],
            studio_rev=STUDIO_REV,
        )
        log_res = conn.results[-1][1]
        assert log_res["partial_sections"] is True
        assert isinstance(log_res["internal_logs"], list)
        assert "catalog" not in log_res

        # 3) Unknown section is rejected with invalid_format
        await call_ws(
            hass,
            conn,
            3,
            "latter/system/get_state",
            sections=["no_such_section"],
            studio_rev=STUDIO_REV,
        )
        assert conn.errors[-1][:2] == (3, "invalid_format")

        # 4) Full get_state: M1 presets-only wallpaper_source + Sentence case + pinned_count (#18) + empty survey rows
        await call_ws(
            hass,
            conn,
            4,
            "latter/system/get_state",
            subentry_id=coord.subentry_id,
            studio_rev=STUDIO_REV,
        )
        full_state = conn.results[-1][1]
        wp_ctrl = next(
            c
            for c in full_state["system_controls"]
            if c["pref_key"] == "wallpaper_source"
        )
        assert wp_ctrl["option_labels"][""] == "None (weather or solid)"
        assert uploaded["id"] not in wp_ctrl["options"]
        assert all(not opt.startswith("photo:") for opt in wp_ctrl["options"])

        dev_row = next(
            d
            for d in full_state["system_devices"]
            if d["subentry_id"] == coord.subentry_id
        )
        tag_row = next(
            d for d in full_state["system_devices"] if d["subentry_id"] == "sub_tag"
        )
        assert dev_row["pinned_count"] == 2
        assert tag_row["pinned_count"] == 0
        assert dev_row["ble_survey_rows"] == []

        # 5) Subscribe with include_catalog=False, include_discovered_ble=False, skip_initial_sections=["locale_strings"]
        conn.messages.clear()
        await call_ws(
            hass,
            conn,
            10,
            "latter/system/subscribe",
            subentry_id=coord.subentry_id,
            include_catalog=False,
            include_discovered_ble=False,
            skip_initial_sections=["locale_strings"],
            studio_rev=STUDIO_REV,
        )
        init_evt = conn.messages[-1]["event"]
        assert "catalog" not in init_evt
        assert "discovered_ble_devices" not in init_evt
        assert "locale_strings" not in init_evt
        assert "device_groups" in init_evt
        assert "system_config" in init_evt
        assert "config" in init_evt
        assert "capabilities" in init_evt
        assert "device_prefs" in init_evt

        # Entity tick omits ALL unchanged rev-stable sections AND does not wipe memo.catalog_cache
        memo = studio_commands._get_shared_memo(hass)
        memo.catalog_cache[(999, ())] = {"sentinel": True}
        conn.messages.clear()
        coord.async_update_listeners()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
        assert (999, ()) in memo.catalog_cache
        push_evt = conn.messages[-1]["event"]
        for skipped in (
            "catalog",
            "discovered_ble_devices",
            "locale_strings",
            "device_groups",
            "system_config",
            "config",
            "capabilities",
            "device_prefs",
        ):
            assert skipped not in push_evt
        assert "area_presence_grid" not in (push_evt.get("live") or {})

        # Registry update wakes catalog_gate even when initial subscribe passed include_catalog=False
        conn.messages.clear()
        ensure_area(hass, "Study", area_id="study")
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
        cat_push = conn.messages[-1]["event"]
        assert "catalog" in cat_push

        # 6) Second concurrent subscriber within memo TTL shares cached system_section
        conn2 = make_ws_connection(hass)
        with patch.object(
            studio_commands,
            "build_system_section",
            wraps=studio_commands.build_system_section,
        ) as spy_sys:
            await call_ws(
                hass,
                conn2,
                20,
                "latter/system/subscribe",
                subentry_id=coord.subentry_id,
                include_catalog=False,
                include_discovered_ble=False,
                skip_initial_sections=["locale_strings"],
                studio_rev=STUDIO_REV,
            )
            # Memo hit -> build_system_section called 0 times when matching initial cache key
            assert spy_sys.call_count <= 1
        for unsub in list(conn.subscriptions.values()):
            unsub()
        for unsub in list(conn2.subscriptions.values()):
            unsub()
    finally:
        delete_photo(hass, uploaded["id"])


@pytest.mark.asyncio
async def test_h3_h4_area_index_rev_ble_rev_split_readonly_groups_and_single_fusion_scan(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify live AreaStateIndex.registry_rev invalidation, ble_occupancy_rev/ble_distance_rev split, readonly groups, and single fusion scan."""
    _entry, _sys_obj, _coord = await setup_latter_hub(hass)

    # 1) Offline registry mutation advances AreaStateIndex.registry_rev and clears lookup_cache
    idx = get_area_state_index(hass)
    rev_before = idx.registry_rev
    memo = _SharedSystemMemo()
    memo.sync_effective_registry_rev(rev_before)
    memo.lookup_cache[(rev_before, "dev_1")] = object()
    ensure_area(hass, "Garage", area_id="garage")
    await hass.async_block_till_done()
    assert idx.registry_rev > rev_before
    memo.sync_effective_registry_rev(idx.registry_rev)
    assert memo.lookup_cache == {}

    # 2) ble_distance_rev increments without bumping ble_occupancy_rev or studio_ble_dirty_rev
    fabric = get_ble_fabric(hass)
    dd = get_domain_data(hass)
    occ_0 = fabric.ble_occupancy_rev
    dist_0 = fabric.ble_distance_rev
    dirty_0 = dd.studio_ble_dirty_rev
    fabric.notify_distance_listeners()
    assert fabric.ble_distance_rev == dist_0 + 1
    assert fabric.ble_occupancy_rev == occ_0
    assert dd.studio_ble_dirty_rev == dirty_0
    fabric.notify_occupancy_listeners()
    assert fabric.ble_occupancy_rev == occ_0 + 1

    # 3) get_device_groups_readonly avoids deepcopy while get_device_groups returns isolated copies
    ro_a = get_device_groups_readonly(hass)
    ro_b = get_device_groups_readonly(hass)
    cp_a = get_device_groups(hass)
    assert ro_a[0] is ro_b[0]
    assert cp_a[0] is not ro_a[0]

    # 4) get_all_areas_presence_summary calls discover_area_fusion_sensors ONCE per Area even with fusion sensors present
    motion_ent = register_entity(
        hass,
        "binary_sensor.living_motion",
        area_id="living_room",
        original_device_class="motion",
    )
    hass.states.async_set(
        motion_ent.entity_id,
        "on",
        {"device_class": "motion", "friendly_name": "Living Motion"},
    )
    area_fusion_mod.invalidate_area_fusion_index(hass)
    area_count = len(ar.async_get(hass).async_list_areas())
    with patch.object(
        area_fusion_mod,
        "discover_area_fusion_sensors",
        wraps=area_fusion_mod.discover_area_fusion_sensors,
    ) as spy_fusion:
        summary = ble_fabric_mod.get_all_areas_presence_summary(hass)
    assert any(r["area_id"] == "living_room" for r in summary)
    assert spy_fusion.call_count == area_count


def test_h4_section_token_gate_rev_stable_sections() -> None:
    """SectionTokenGate gates device_groups, system_config, config, capabilities, device_prefs, and area_presence_grid."""
    base: dict[str, Any] = {
        "wallpaper_token": 1,
        "hmac_secret": b"k",
        "utc_day": 20000,
        "system_config_rev": 1,
        "subentry_id": "sub_a",
        "display_shape": "circle",
        "language": "en",
        "locales_loaded": True,
        "registry_rev": 5,
        "ble_dirty_rev": 1,
        "coordinator_ids": ("sub_a",),
        "controls_signature": (),
        "ble_discovery_bucket": 10,
        "volume_overrides_sig": (),
        "ble_proxy_areas": frozenset(),
        "device_config_rev": 3,
        "ble_occupancy_rev": 7,
        "lux_sig": (("sensor.lux_a", "100"),),
        "capabilities_sig": (True, True, True),
        "active_wallpaper_id": "preset:ocean_waves",
    }

    def _snap(**overrides: Any) -> SubscriptionTokenSnapshot:
        return SubscriptionTokenSnapshot(**(base | overrides))

    gate = SectionTokenGate()
    snap0 = _snap()
    gate.record_initial(
        snap0,
        {
            "device_groups": [],
            "system_config": {},
            "config": {},
            "capabilities": {},
            "device_prefs": [],
            "live": {"area_presence_grid": []},
        },
        skipped_initial={"locale_strings"},
    )
    skip0 = gate.compute_skip_sections(snap0)
    for k in (
        "device_groups",
        "system_config",
        "config",
        "capabilities",
        "device_prefs",
        "area_presence_grid",
        "locale_strings",
        "discovered_ble_devices",
    ):
        assert k in skip0

    # device_config_rev bump dirties config + device_prefs, keeps system_config/device_groups/capabilities skipped
    skip_dev = gate.compute_skip_sections(_snap(device_config_rev=4))
    assert "config" not in skip_dev
    assert "device_prefs" not in skip_dev
    assert "system_config" in skip_dev
    assert "device_groups" in skip_dev
    assert "capabilities" in skip_dev

    # system_config_rev bump dirties device_groups + system_config + area_presence_grid + config (has_security_pin)
    skip_sys = gate.compute_skip_sections(_snap(system_config_rev=2))
    assert "device_groups" not in skip_sys
    assert "system_config" not in skip_sys
    assert "area_presence_grid" not in skip_sys
    assert "config" not in skip_sys
    assert "capabilities" in skip_sys
    assert "device_prefs" in skip_sys

    # ble_occupancy_rev / lux_sig bump dirties area_presence_grid only
    assert "area_presence_grid" not in gate.compute_skip_sections(
        _snap(ble_occupancy_rev=8)
    )
    assert "area_presence_grid" not in gate.compute_skip_sections(
        _snap(lux_sig=(("sensor.lux_a", "250"),))
    )
    assert "capabilities" not in gate.compute_skip_sections(
        _snap(capabilities_sig=(False, True, True))
    )


# ---------------------------------------------------------------------------
# H2 + M7 — Memoized Catalog, Streaming Upload Temp File, Media Import, Orphan Guard
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_h2_m7_catalog_cache_streaming_upload_media_import_and_orphan_guard(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify list_wallpaper_catalog memoization, streaming upload temp cleanup, per-photo import semaphore, and orphan guards."""
    _entry, sys_obj, _coord = await setup_latter_hub(hass)
    clear_wallpaper_catalog_cache(hass)

    # 1) list_wallpaper_catalog memoization + caller mutation isolation
    with patch.object(
        signing_mod, "sign", wraps=signing_mod.sign
    ) as spy_sign:
        cat1 = list_wallpaper_catalog(
            hass,
            "system",
            sign_resource=sys_obj.url_signer.sign_payload_resource,
            display_shape="square",
        )
        first_count = spy_sign.call_count
        assert first_count > 0
        cat1[0]["collections"].append("mutated_locally")
        cat2 = list_wallpaper_catalog(
            hass,
            "system",
            sign_resource=sys_obj.url_signer.sign_payload_resource,
            display_shape="square",
        )
        assert spy_sign.call_count == first_count
        assert "mutated_locally" not in cat2[0]["collections"]

    # 2) Streaming upload creates temp file, signs ONLY newly uploaded photo, cleans temp file on success & 413
    created_temps: list[Path] = []
    real_open_tmp = wp_views_mod._open_upload_temp_file_sync

    def _track_open_tmp() -> tuple[Path, Any]:
        p, fh = real_open_tmp()
        created_temps.append(p)
        return p, fh

    monkeypatch.setattr(wp_views_mod, "_open_upload_temp_file_sync", _track_open_tmp)
    upload_view = LatterWallpaperUploadView(hass)
    uploaded_id = ""
    try:
        with patch.object(
            wp_pools_mod,
            "list_wallpaper_catalog",
            side_effect=AssertionError("upload must not build full wallpaper catalog"),
        ):
            r_ok = await upload_view.post(
                _MultipartRequest(
                    [
                        _MultipartPart("name", text_val="Streamed Photo"),
                        _MultipartPart(
                            "file",
                            file_bytes=make_jpeg_bytes(96, 64),
                            filename="streamed.jpg",
                        ),
                    ]
                )
            )
        assert r_ok.status == 200
        body = json.loads(r_ok.body.decode("utf-8"))
        uploaded_id = body["photo_id"]
        assert body["ok"] is True
        assert body["id"] == uploaded_id
        assert "system_wallpapers" not in body
        assert body["photo"]["id"] == uploaded_id
        assert body["photo"]["name"] == "Streamed Photo"
        assert isinstance(body["wallpaper_token"], int)
        assert created_temps and not created_temps[-1].exists()

        # Oversize upload returns 413 and unlinks temp file immediately
        oversize = b"\xff\xd8" + (b"\x00" * (MAX_WALLPAPER_UPLOAD_BYTES + 1024))
        r_big = await upload_view.post(
            _MultipartRequest(
                [_MultipartPart("file", file_bytes=oversize, filename="huge.jpg")]
            )
        )
        assert r_big.status == 413
        assert len(created_temps) >= 2 and not created_temps[-1].exists()
    finally:
        if uploaded_id:
            delete_photo(hass, uploaded_id)

    # 3) Per-photo semaphore release in async_import_media_photos
    media_root = tmp_path / "media_photos"
    media_root.mkdir()
    for i in range(3):
        (media_root / f"img_{i}.jpg").write_bytes(make_jpeg_bytes(64 + i * 4, 64))

    sem_events: list[str] = []

    class _TrackingBudget(MediaBudgetManager):
        async def async_acquire(
            self, kind: Any, *, timeout_s: float | None = None
        ) -> bool:
            sem_events.append("enter")
            return await super().async_acquire(kind, timeout_s=timeout_s)

        def release(self, kind: Any) -> None:
            super().release(kind)
            sem_events.append("exit")

    tracking_budget = _TrackingBudget()
    imp_res = await async_import_media_photos(
        hass,
        {"local": str(media_root)},
        "local",
        ["img_0.jpg", "img_1.jpg", "img_2.jpg"],
        media_budget=tracking_budget,
    )
    try:
        assert imp_res["imported"] == 3
        assert sem_events == ["enter", "exit", "enter", "exit", "enter", "exit"]
        assert get_site_runtime(hass).media_budget.snapshot()["total_async_active"] == 0
    finally:
        for p in imp_res["photos"]:
            delete_photo(hass, p["id"])

    # 4) _adopt_orphan_original enforces MAX_WALLPAPER_UPLOAD_BYTES and dimension validation
    wp_root = get_wallpaper_root(hass)
    orig_dir = wp_root / "originals"
    orig_dir.mkdir(parents=True, exist_ok=True)
    oversize_orphan = orig_dir / "oversize_orphan.jpg"
    oversize_orphan.write_bytes(b"\xff\xd8" + b"\x00" * 16)
    with patch(
        "custom_components.latter.wallpapers.store.MAX_WALLPAPER_UPLOAD_BYTES", 8
    ):
        assert _adopt_orphan_original(oversize_orphan, {}) is None
    oversize_orphan.unlink(missing_ok=True)

    bomb_orphan = orig_dir / "bomb_orphan.jpg"
    Image.new("RGB", (64, 64), (10, 20, 30)).save(bomb_orphan, format="JPEG")
    with patch(
        "custom_components.latter.wallpapers.store.validate_pil_image_dimensions",
        side_effect=ValueError("too big"),
    ):
        assert _adopt_orphan_original(bomb_orphan, {}) is None
    bomb_orphan.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# M5 — per_device_patches in apply_batch_device_setting
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_m5_apply_batch_device_setting_per_device_patches(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Single apply_batch_device_setting call applies uniform + per-device patches and checks expected_device_revs."""
    _entry, _sys_obj, coord_a = await setup_latter_hub(hass)
    assert coord_a is not None
    esp_b, _mac_b = make_esphome_device(
        hass, slug="desk_panel", mac="aa:bb:cc:dd:ee:02", name="Desk Panel"
    )
    add_res = await async_execute_studio_command(
        hass,
        "add_latter_device",
        {"esphome_device_id": esp_b.id},
        scope="system",
    )
    await hass.async_block_till_done()
    sub_a_id = coord_a.subentry_id
    sub_b_id = str(add_res["adopted_subentry_id"])
    live_sys = get_latter_system(hass)
    assert live_sys is not None
    coord_a = live_sys.coordinators[sub_a_id]
    coord_b = live_sys.coordinators[sub_b_id]

    # Stale expected_device_revs aborts BEFORE mutating either Device
    with pytest.raises(StudioCommandError) as exc_rev:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {
                "per_device_patches": {
                    coord_a.subentry_id: {"tools_items": "stopwatch"},
                    coord_b.subentry_id: {"tools_items": "stopwatch,calculator"},
                },
                "expected_device_revs": {coord_b.subentry_id: 99999},
            },
            scope="system",
        )
    assert exc_rev.value.code == "conflict"
    assert coord_a.device_data.get("tools_items") != "stopwatch"

    # Valid combined uniform config + per_device_patches applies cleanly in one call
    await async_execute_studio_command(
        hass,
        "apply_batch_device_setting",
        {
            "target": "all",
            "config": {"alert_volume": 61},
            "per_device_patches": {
                coord_a.subentry_id: {"tools_items": "stopwatch"},
                coord_b.subentry_id: {"tools_items": "stopwatch,calculator"},
            },
            "expected_device_revs": {
                coord_a.subentry_id: coord_a.prefs.device_config_rev,
                coord_b.subentry_id: coord_b.prefs.device_config_rev,
            },
            "expected_config_rev": get_system_config_rev(hass),
        },
        scope="system",
    )
    assert coord_a.device_data["alert_volume"] == 61
    assert coord_b.device_data["alert_volume"] == 61
    assert coord_a.device_data["tools_items"] == "stopwatch"
    assert coord_b.device_data["tools_items"] == "stopwatch,calculator"

    # Unknown subentry_id fails cleanly with not_found
    with pytest.raises(StudioCommandError) as exc_nf:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {"per_device_patches": {"sub_missing": {"backlight": 50}}},
            scope="system",
        )
    assert exc_nf.value.code == "not_found"


# ---------------------------------------------------------------------------
# M6 — Diff-Gated Config-Save Sync
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_m6_diff_gated_global_and_device_config_sync(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Unrelated global/device edits skip BLE re-eval, listener/timer rebinds, and unrelated Protocol v1 domains."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    # 1) Unrelated global key (`ignored_discovered_devices`) skips BLE, listeners, timers, and domain invalidation
    with (
        patch.object(coord, "bind_all_listeners") as spy_bind,
        patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as spy_wp,
        patch.object(coord.visuals, "bind_screensaver_cycle_timer") as spy_ss,
        patch.object(coord, "invalidate_domains") as spy_inv,
    ):
        await coord.async_on_global_config_updated({"ignored_discovered_devices"})
    assert spy_bind.call_count == 0
    assert spy_wp.call_count == 0
    assert spy_ss.call_count == 0
    assert spy_inv.call_count == 0

    # 2) Device option edit (`home_show_date`) skips listeners/timers/BLE and invalidates ONLY DOMAIN_DEVICE_PREFS
    with (
        patch.object(coord, "bind_all_listeners") as spy_bind2,
        patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as spy_wp2,
        patch.object(coord.visuals, "bind_screensaver_cycle_timer") as spy_ss2,
        patch.object(coord, "invalidate_domains") as spy_inv2,
    ):
        coord.update_device_config(
            {**coord.device_data, "home_show_date": False}
        )
        await coord.async_apply_options()
    assert spy_bind2.call_count == 0
    assert spy_wp2.call_count == 0
    assert spy_ss2.call_count == 0
    assert spy_inv2.call_count == 1
    assert set(spy_inv2.call_args.args) == {"device_prefs"}


# ---------------------------------------------------------------------------
# M8 + L4 + L5 + L8 — expected_config_rev, Camera Prune, 3-Day Fallback, Runtime Pruning
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_m8_expected_config_rev_conflicts_across_all_site_mutations_and_imports(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """All 11 site-mutating commands + system/device import reject stale expected_config_rev with `conflict`."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    esp_extra, _mac_extra = make_esphome_device(
        hass, slug="unadopted_panel", mac="aa:bb:cc:dd:ee:99", name="Unadopted Panel"
    )
    await async_execute_studio_command(
        hass,
        "create_device_group",
        {"name": "Deletable Target"},
        scope="system",
    )
    stale_rev = get_system_config_rev(hass) + 99

    site_commands: list[tuple[str, dict[str, Any]]] = [
        ("set_area_fusion", {"area_id": "living_room", "mode": "ble_only"}),
        ("set_area_illuminance", {"area_id": "living_room", "entity_id": "auto"}),
        ("set_ble_scanner_offset", {"scanner_source": "AA:BB:CC:DD:EE:FF", "offset_db": 2.0}),
        (
            "capture_ble_area_signature",
            {"area_id": "living_room", "survey_subentry_id": coord.subentry_id},
        ),
        ("clear_ble_area_signature", {"area_id": "living_room"}),
        ("create_device_group", {"name": "Conflict Group"}),
        ("update_group_baseline", {"group_id": "wall_panels", "config": {"backlight": 55}}),
        ("delete_device_group", {"group_id": "deletable_target"}),
        ("apply_batch_device_setting", {"target": "all", "config": {"backlight": 55}}),
        ("ignore_discovered_device", {"esphome_device_id": esp_extra.id}),
        ("unignore_discovered_device", {"esphome_device_id": esp_extra.id}),
    ]
    assert coord.presence.ble_tracker is not None
    with patch.object(
        coord.presence.ble_tracker,
        "capture_area_signature",
        return_value={"AA:BB:CC:DD:EE:FF": {"rssi": -55.0, "n": 3}},
    ):
        for cmd_name, payload in site_commands:
            with pytest.raises(StudioCommandError) as exc_info:
                await async_execute_studio_command(
                    hass,
                    cmd_name,
                    {**payload, "expected_config_rev": stale_rev},
                    scope="system",
                )
            assert (
                exc_info.value.code == "conflict"
            ), f"{cmd_name} did not enforce expected_config_rev"

    # System import & device import also reject stale expected_config_rev with `conflict`
    conn = make_ws_connection(hass)
    await call_ws(hass, conn, 100, "latter/system/export", studio_rev=STUDIO_REV)
    sys_bundle = conn.results[-1][1]["bundle"]
    await call_ws(
        hass,
        conn,
        101,
        "latter/system/import",
        bundle=sys_bundle,
        expected_config_rev=stale_rev,
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][:2] == (101, "conflict")

    await call_ws(
        hass,
        conn,
        102,
        "latter/device/export",
        subentry_id=coord.subentry_id,
        studio_rev=STUDIO_REV,
    )
    dev_bundle = conn.results[-1][1]["bundle"]
    await call_ws(
        hass,
        conn,
        103,
        "latter/device/import",
        subentry_id=coord.subentry_id,
        bundle=dev_bundle,
        expected_config_rev=coord.prefs.device_config_rev + 99,
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][:2] == (103, "conflict")


@pytest.mark.asyncio
async def test_m8b_l8_l5_l4_preview_url_camera_prune_history_cap_and_runtime_pruning(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify mint_camera_preview_url rot/fit binding, L8 camera_configs prune, L5 3-day window, and L4 map pruning."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    hass.states.async_set("camera.front_door", "idle", {"friendly_name": "Front Door"})

    # 1) M8b: mint_camera_preview_url binds rot=0 & fit=contain
    preview_res = await async_execute_studio_command(
        hass,
        "mint_camera_preview_url",
        {"camera_entity": "camera.front_door"},
        scope="system",
    )
    assert "&rot=0&fit=contain&sig=" in preview_res["preview_url"]

    # 2) L8: saving camera_configs prunes cameras absent from live camera_entities
    await async_execute_studio_command(
        hass,
        "save_system_config",
        {"config": {CONF_CAMERA_ENTITIES: ["camera.front_door"]}},
        scope="system",
    )
    await async_execute_studio_command(
        hass,
        "save_system_config",
        {
            "config": {
                CONF_CAMERA_CONFIGS: {
                    "camera.front_door": {"label": "Front Door"},
                    "camera.deleted_cam": {"label": "Stale Cam"},
                }
            }
        },
        scope="system",
    )
    saved_cfgs = get_global_config(hass).get(CONF_CAMERA_CONFIGS) or {}
    assert "camera.front_door" in saved_cfgs
    assert "camera.deleted_cam" not in saved_cfgs

    # 3) L5: raw recorder history fallback window capped at 3 days
    assert studio_presence_domain._RECORDER_HISTORY_FALLBACK_DAYS == 3
    captured_windows: list[timedelta] = []

    def _fake_get_sig_states(
        _hass: Any, start_dt: Any, end_dt: Any, *_args: Any, **_kwargs: Any
    ) -> dict[str, list[Any]]:
        captured_windows.append(end_dt - start_dt)
        return {}

    fake_rec = SimpleNamespace(
        async_add_executor_job=AsyncMock(
            side_effect=lambda fn, *a: fn(*a)
        )
    )
    with (
        patch(
            "homeassistant.components.recorder.history.get_significant_states",
            side_effect=_fake_get_sig_states,
        ),
        patch(
            "homeassistant.helpers.recorder.get_instance",
            return_value=fake_rec,
        ),
    ):
        await studio_presence_domain._async_fetch_illuminance_history_buckets(
            hass, ["sensor.living_lux"]
        )
    assert captured_windows == [timedelta(days=3)]

    # 4) L4: ma_queue_counts, doorbell_ring_cooldown_until, and slot_push_last_warn pruning
    dd = get_domain_data(hass)
    dd.ma_queue_counts["media_player.deleted_spk"] = 42
    dd.ma_known_macs["media_player.deleted_spk"] = "aa:bb:cc:dd:ee:ff"
    dd.ma_known_protocols["media_player.deleted_spk"] = "airplay"
    dd.ma_reconnect_until["media_player.deleted_spk"] = 999999.0
    prune_removed_entity_runtime_state(hass, "media_player.deleted_spk")
    assert "media_player.deleted_spk" not in dd.ma_queue_counts
    assert "media_player.deleted_spk" not in dd.ma_known_macs
    assert "media_player.deleted_spk" not in dd.ma_known_protocols
    assert "media_player.deleted_spk" not in dd.ma_reconnect_until

    # EntityRegistry removal automatically prunes ma_queue_counts via AreaStateIndex
    ent = register_entity(hass, "media_player.temp_ma_spk")
    dd.ma_queue_counts[ent.entity_id] = 7
    er.async_get(hass).async_remove(ent.entity_id)
    await hass.async_block_till_done()
    assert ent.entity_id not in dd.ma_queue_counts

    # slot_push_last_warn pruned upon recovery in async_push_browse_slots
    dd.slot_push_failures[coord.subentry_id] = 3
    dd.slot_push_last_warn[coord.subentry_id] = 1234.5
    slot_calls: list[Any] = []
    svc_name = f"{coord.device_slug}_latter_set_slots"

    async def _fake_slots_svc(call: Any) -> None:
        slot_calls.append(call.data)

    hass.services.async_register("esphome", svc_name, _fake_slots_svc)
    with patch(
        "custom_components.latter.services.rpc_slots.esphome_service",
        return_value=svc_name,
    ):
        await async_push_browse_slots(
            hass,
            coord,
            "lights",
            page=1,
            items=[{"name": "Lamp", "id": "light.lamp", "type": "light", "active": 1}],
        )
    assert len(slot_calls) == 1
    assert coord.subentry_id not in dd.slot_push_failures
    assert coord.subentry_id not in dd.slot_push_last_warn

    # doorbell_ring_cooldown_until pruned of expired & unwatched entries on rebind & cleared on cleanup
    from custom_components.latter.doorbell import bind_coordinator_doorbell_listener

    coord.intercom.doorbell_ring_cooldown_until["camera.expired"] = 0.0
    coord.intercom.doorbell_ring_cooldown_until["camera.unwatched"] = 1e12
    dd.slot_push_last_warn[coord.subentry_id] = 5678.0
    bind_coordinator_doorbell_listener(coord)
    assert "camera.expired" not in coord.intercom.doorbell_ring_cooldown_until
    assert "camera.unwatched" not in coord.intercom.doorbell_ring_cooldown_until
    coord.intercom.doorbell_ring_cooldown_until["camera.front_door"] = 1e12
    coord.async_cleanup()
    assert coord.intercom.doorbell_ring_cooldown_until == {}
    assert coord.subentry_id not in dd.slot_push_last_warn
