"""Tests for MDI binary catalog (`mdi_pack.py`), `icon_pack` packing, and on-demand pushes."""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.latter import mdi_pack
from custom_components.latter.const import PROTOCOL_CAP_BITS
from custom_components.latter.coordinator.protocol_transport import (
    CoordinatorTransport,
    _collect_dirty_proto_icon_slugs,
)
from custom_components.latter.mdi_pack import (
    MdiCatalog,
    get_mdi_catalog,
    is_core_mdi_icon,
    mdi_icon_hash,
    resolve_non_core_icon_bytecodes,
    warm_mdi_catalog,
)
from custom_components.latter.protocol_codec import DomainPayloadPacker


def test_mdi_catalog_loads_and_distinguishes_core_vs_exotic() -> None:
    """Catalog loads all 7,447 icons, marks curated Core Pack icons, and decodes exotic ones."""
    cat = get_mdi_catalog()
    assert cat.icon_count == 7447
    assert 300 <= cat.core_count <= 700
    assert cat.mdi_version == "7.4.47"

    # Core icons are flagged and skipped by resolve_non_core_icon_bytecodes
    assert is_core_mdi_icon("mdi:lightbulb")
    assert is_core_mdi_icon("mdi:lightbulb-outline")
    assert is_core_mdi_icon("mdi:home")
    assert resolve_non_core_icon_bytecodes(["mdi:lightbulb", "mdi:home"]) == {}

    # Exotic icons exist in catalog, are NOT in Core Pack, and decode to non-empty bytecode
    assert cat.has_icon("mdi:abacus")
    assert not is_core_mdi_icon("mdi:abacus")
    resolved = resolve_non_core_icon_bytecodes(["mdi:abacus"])
    abacus_hex = f"{mdi_icon_hash('mdi:abacus'):08x}"
    assert abacus_hex in resolved
    raw_bc = base64.b64decode(resolved[abacus_hex])
    assert 4 <= len(raw_bc) <= 1024


def test_mdi_catalog_resolves_outline_counterpart_and_respects_already_pushed() -> None:
    """Exotic icon resolution includes `-outline`/solid pairs and skips already-pushed hashes."""
    # `mdi:alien` and `mdi:alien-outline` are exotic pair icons outside the Core Pack
    cat = MdiCatalog()
    assert cat.has_icon("mdi:alien")
    assert cat.has_icon("mdi:alien-outline")
    assert not cat.is_core_icon("mdi:alien")

    both = cat.resolve_non_core_bytecodes(["mdi:alien"])
    h_solid = mdi_icon_hash("mdi:alien")
    h_outline = mdi_icon_hash("mdi:alien-outline")
    assert f"{h_solid:08x}" in both
    assert f"{h_outline:08x}" in both

    # Skipping already-pushed solid hash leaves only outline
    only_outline = cat.resolve_non_core_bytecodes(
        ["mdi:alien"], already_pushed={h_solid}
    )
    assert f"{h_solid:08x}" not in only_outline
    assert f"{h_outline:08x}" in only_outline


def test_pack_icon_pack_chunks_deterministically() -> None:
    """`DomainPayloadPacker.pack_icon_pack` chunks maps at `chunk_size` with monotonic revs."""
    packer = DomainPayloadPacker(epoch=77)
    icon_map = {f"{0x10000000 + i:08x}": "ACgoBA==" for i in range(20)}
    rev, frames = packer.pack_icon_pack(icon_map, chunk_size=16)
    assert len(frames) == 2
    f0 = json.loads(frames[0])
    f1 = json.loads(frames[1])
    assert f0["v"] == 1 and f0["e"] == 77
    assert f1["r"] == f0["r"] + 1 == rev
    assert len(f0["d"]["icons"]) == 16
    assert len(f1["d"]["icons"]) == 4


def test_collect_dirty_proto_icon_slugs_extracts_area_and_shortcuts() -> None:
    """Slug collector reads `area_icon` and dock/pinned `i` fields from compact JSON frames."""
    area_frame = json.dumps({"v": 1, "e": 1, "r": 1, "d": {"area_icon": "mdi:abacus"}})
    sc_frame = json.dumps(
        {
            "v": 1,
            "e": 1,
            "r": 1,
            "d": {
                "dock_items": [{"k": "entity", "i": "mdi:alien"}],
                "pinned_items": [{"k": "entity", "i": "mdi:lightbulb"}],
            },
        }
    )
    slugs = _collect_dirty_proto_icon_slugs(
        [("area_telemetry", area_frame)], [sc_frame]
    )
    assert slugs == ["mdi:abacus", "mdi:alien", "mdi:lightbulb"]


@pytest.mark.asyncio
async def test_async_push_non_core_icons_gates_and_deduplicates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`async_push_non_core_icons` offloads cold catalog load to executor, gates, and deduplicates."""
    cold_catalog = MdiCatalog()
    assert not cold_catalog.is_loaded
    monkeypatch.setattr(mdi_pack, "_DEFAULT_CATALOG", cold_catalog)

    hass = MagicMock()
    hass.services = MagicMock()
    hass.services.async_call = AsyncMock()
    hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))

    cap_bit = 1 << PROTOCOL_CAP_BITS["icon_cache"]
    coord = SimpleNamespace(
        hass=hass,
        esphome_device_id="dev1",
        is_cleaned_up=False,
        is_ble_tag=False,
        supports_icon_cache=True,
        firmware_proto_caps=cap_bit,
    )
    transport = SimpleNamespace(
        _coord=coord,
        entered_hibernate=False,
        pushed_icon_hashes=set(),
        packer=DomainPayloadPacker(epoch=5),
        is_transport_unavailable=lambda: False,
    )

    # First call offloads cold catalog preload to executor and pushes exotic icon once
    ok = await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus", "mdi:lightbulb"], svc="desk_latter_push_v1"
    )
    assert ok is True
    assert cold_catalog.is_loaded
    assert hass.async_add_executor_job.await_count == 1
    assert hass.async_add_executor_job.await_args.args == (warm_mdi_catalog,)
    assert hass.services.async_call.await_count == 1
    call_args = hass.services.async_call.await_args
    assert call_args.args[0] == "esphome"
    assert call_args.args[1] == "desk_latter_push_v1"
    assert call_args.args[2]["domain"] == "icon_pack"
    assert mdi_icon_hash("mdi:abacus") in transport.pushed_icon_hashes

    # Second call with same slug skips executor preload and is deduplicated (0 additional calls)
    ok2 = await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert ok2 is True
    assert hass.async_add_executor_job.await_count == 1
    assert hass.services.async_call.await_count == 1

    # Clearing pushed_icon_hashes (reboot) causes re-push without reloading catalog
    transport.pushed_icon_hashes.clear()
    await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert hass.async_add_executor_job.await_count == 1
    assert hass.services.async_call.await_count == 2

    # Legacy/no-cache firmware skips cleanly
    transport.pushed_icon_hashes.clear()
    coord.supports_icon_cache = False
    await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert hass.services.async_call.await_count == 2
