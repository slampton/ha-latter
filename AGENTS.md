# `ha-latter` Agent & Contributor Guide

`ha-latter` (`Apache-2.0`, Home Assistant 2026.12+) is the local-push Home Assistant middleware and **Latter Studio** control plane for Latter ESPHome Devices and the Bluetooth Area presence fabric.

---

## 1. Zero-Cycle Functional Architecture (`custom_components/latter/`)

Do **not** create backward-compatibility shims, `try/except ImportError` wrappers, artificial line-count file splits, linear mixin inheritance chains, or upward/cyclic imports. Organize modules by **functional domain cohesion** with bounded McCabe complexity (`ruff` `C901 <= 18`), while `tools/verify_ha.py` enforces **Tarjan SCC zero cycles** (including implicit Python `pkg/__init__.py` imports) across 3 coarse architectural boundaries:

- **Pure Stdlib Leaves (Zero `homeassistant`/`voluptuous`/`probatio`/`aiohttp`/`PIL`)**:
  - `const.py` (authoritative domain constants, `PUBLIC_SERVICES`, `ALL_RPC_METHODS`, `INTEGRATION_VERSION`, `MIN_PROTOCOL_REV`, `SUPPORTED_PROTOCOL_REV`, `PROTOCOL_CAP_BITS`, `STUDIO_REV`, `WALLPAPER_MAX_DIM = 1280`; imports `PROTOCOL_V1_DATA` / `STUDIO_CONTRACT` from `protocol_specs.py`), `config_defaults.py`, `repairs_keys.py`, `protocol_specs.py` (loads `protocol_v1.json` + `studio_contract.json` once, merging `device_pref_specs` 1:1 with `device_pref_ui` and `catalog_ui`), `mdi_pack.py` (lazy binary loader over `data/mdi_catalog.bin` serving all 7,447 `@mdi/js` Bezier icons + 432-icon core bitset for Protocol v1 `icon_pack` dynamic pre-push), `protocol_codec.py` (100% Compact JSON Protocol v1 packers including `icon_pack`, `clean_proto_text()`, UTF-8 truncation), `protocol_shortcuts.py` (shortcut icons, live states, value text, and JSON wire builders), `protocol_policy.py` (HKDF-SHA256 PIN session key derivation, `v1:` HMAC-SHA256 PIN wrapping, persisted `PinLockoutTracker`, PBKDF2), `presence/ble_math.py`, and `studio/settings_cleaners.py`.
- **Domain & Registry Tier (Never imports Coordinator, Services, HTTP views, Studio WS/panel, Repairs, or Diagnostics)**:
  - `media_cache.py`, `hub_registry.py` (`LatterSystemHub`, `LatterDomainData`, `DOMAIN_DATA_KEY: HassKey[LatterDomainData]`, `AreaStateIndex`, `get_system_config_lock`, `iter_coordinators`), `http/signing.py` (`UrlSigner`), `studio/state_gates.py`, `identity.py`, `feeds.py`, `remotes.py`, `doorbell.py`, `backup.py`.
  - Subpackages: `areas/{registry,sync,telemetry,curation,actions,catalogs}.py` (`sync.py:sync_esphome_device_area` is the sole device-area mutation boundary), `cameras/{audio_streams,capabilities,transcode,stream_hub}.py`, `groups/{esphome_inspector,device_groups}.py`, `media/{linking,ma_backend,lyrics,browse,tts_queue,playback,state_payload}.py`, `presence/{ble_registry,area_fusion,ble_discovery,ble_tracker,ble_fabric}.py`, `wallpapers/{models,store,media_import,pools}.py`.
- **Orchestration & Endpoint Tier**:
  - `coordinator/{__init__,runtime,area_follow,ble_presence,device_sync,hello_prefs,protocol_transport,visuals,core}.py` (unified `LatterCoordinator` facade with zero-cycle functional collaborators — zero fake mixins, clean static re-exports, zero external `coord._*` accesses; same-`boot_id` delta reconnect sync + battery display-off non-wake push deferral), `hub_sync.py`, `services/{rpc_slots,rpc_receiver,rpc_dispatcher,public_actions}.py` + `services.yaml` (singleton `O(1)` `esphome.latter_rpc` event router, `MAX_RPC_BYTES = 16384`, `RpcDeduplicator`, automatic `Recorder.exclude_event_types` registration, dual-source `esphome_entry.runtime_data.available` + `async_subscribe_device_updated` availability, deferred reconnect fallback protecting offline `dirty_prefs`, public actions vs private `LatterRpcDispatcher`), `http/{signing,proxy_views,wallpaper_views,camera_views}.py` (RFC 5869 HKDF-SHA256 `"assets"` / `"privacy"` subkeys bound to `privacy_subkey_epoch`, `_DEFAULT_MAX_DIM = 1920`, LAN-only device wallpaper views), `repairs.py` (incl. non-blocking auto-clearing `outdated_firmware` warning repair), `diagnostics.py`, `studio/{panel,payload,commands,system_commands,device_commands,schema_helpers}.py` (`async_execute_studio_command()` seam).
- **Integration Root & 8 Entity Platforms (Never imported by lower modules; platforms never import each other or `__init__`/`config_flow`)**:
  - `__init__.py` (`LatterConfigEntry = ConfigEntry[LatterRuntimeData]` on `entry.runtime_data`, registers HTTP views), `config_flow.py` (`LatterConfigFlow.VERSION = 1`), and `binary_sensor.py`, `button.py`, `device_tracker.py`, `light.py`, `number.py`, `select.py`, `sensor.py`, `switch.py`.

---

## 2. Non-Negotiable Engineering Invariants

1. **Strict Bound Identity**: Every Latter display subentry stores `esphome_device_id` and MAC, declaring `identifiers={(DOMAIN, format_mac(mac))}` and `via_device_id`. Resolve ESPHome entities, `esphome.<node>_*` services (`esphome_service()`), Music Assistant players, Areas, and camera sibling speakers strictly by exact ID/MAC — never by substring or first-device fallback. Never assign `self.device_entry` directly.
2. **Foreign Registry & Security Boundaries**: Never mutate devices or entities owned by other integrations (zero `async_update_entity()` calls anywhere in `ha-latter`). *Sole device-registry exception*: `areas/sync.py:sync_esphome_device_area` updating `area_id` on the Device's own bound `esphome_device_id` (and child `via_device` Latter Device) for roaming **Voice Follows Me** (`stationary == 0`) or administrator Static **Assigned Area** sync. Lock and alarm commands require explicit verbs (`lock`/`unlock`, `arm_*`/`disarm` — never `toggle`); `alarm_control_panel` numeric codes pass straight through per `alarm_caps` (`code_format == "number"`), while opening locks, garage covers, and code-less alarms enforce `security_pin_policy` (`auto` / `allow` / `require_pin` / `block`).
3. **Signed Zero-WAN HTTP Views**: Every unauthenticated `/api/latter/*` view verifies a scoped HMAC `sig` binding all server-chosen parameters (`camera_audio:<entity_id>|<nr>|<fmt>`, `camera:<entity_id>|<w>|<h>|<shape>`, etc.) with zero cloud/WAN requests. `POST /api/latter/wallpaper/upload` requires an authenticated Home Assistant admin user. Resolve LAN IPv4 asynchronously without blocking sockets on the event loop.
4. **Latter Studio (`frontend_src/` -> `custom_components/latter/frontend/latter-studio.js`)**: Authored in strict TypeScript (`ES2023` / Baseline Widely Available browser target for Home Assistant 2026.12+: native `<dialog closedby>`, `[popover]`, `<search>`, `scrollbar-width: auto`, semantic heading hierarchy `<h1..h3>`) on stock `lit` and bundled via stock `esbuild` (`build.mjs`, `D-078`). Read [`docs/studio-design.md`](docs/studio-design.md) (Active Spec + Standing Decisions Index; consult `docs/archive/studio-decisions-v0.9.md` on demand when altering a specific `D-xxx`) and follow the zero-cycle Studio DAG (`build/guardrails.mjs`: Tarjan SCC over `esbuild` `metafile` + 4 coarse directory boundaries). Use HA CSS theme variables in `:host`, `websocket_api` (`hass.callWS`) for all state/commands (except the single Bearer-authenticated multipart XHR in `src/api/ws-client.ts` to `/api/latter/wallpaper/upload`), and never touch `localStorage.hassTokens`, `hass-subpage`, or shadow-root internals.
5. **Terminology & Translations**: Use Home Assistant terminology (`System`, `Sites`, `Areas`, `Devices`, `Roles`, `Policies`, `Bridges` — never `"household"`, `"fleet"`, or spatial `"room"`). Keep `strings.json` and `translations/en.json` byte-identical.

---

## 3. Branching & Local Verification

All changes land on `dev` (`validate.yml` fast-forwards `main` on green CI). Run from `ha-latter/`:

```bash
python tools/gen_studio_schema.py --check
python tools/verify_ha.py
node --no-warnings frontend_src/build.mjs --check --typecheck
npm --prefix frontend_src test
ruff check custom_components/latter tests tools
mypy custom_components/latter
pytest tests --cov=custom_components.latter --cov-fail-under=95 -q
```
