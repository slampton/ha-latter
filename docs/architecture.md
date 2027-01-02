# Latter System Architecture

Latter is a two-repository local smart-display and Bluetooth Area-presence platform for Home Assistant (`ha-latter` + [`esphome-latter-core`](https://github.com/slampton/esphome-latter-core)). Every supported ESP32-S3 and ESP32-P4 touch display runs the **exact same compiled C++20 companion OS**, while all entity curation, media transcoding, discrete Area BLE presence, non-Latin script transliteration, security policies, and visual configuration live in Home Assistant and **Latter Studio**.

---

## 1. Architectural Philosophy: Smart Local Brain, Deterministic Real-Time Body

Microcontrollers (`ESP32-S3` with 8 MB PSRAM and `ESP32-P4` with 32 MB PSRAM + `ESP32-C6` radio) excel at **instant boot, sub-millisecond battery light-sleep wakeups, 60 fps touch input, real-time 48 kHz audio/wake-word processing, and raw-HCI Bluetooth radio timing**. Conversely, microcontrollers are poorly suited to parsing large Home Assistant entity graphs, transcoding 4K RTSP security cameras, resizing progressive JPEGs/WebPs, shaping multi-megabyte CJK/Cyrillic fonts, managing WAN TLS certificates, or running heavy retained-mode GUI object trees.

Latter divides responsibilities cleanly across that hardware boundary with **zero cloud dependencies**:

- **The Local Brain (`ha-latter` on Home Assistant):** Performs all heavy state indexing, entity curation, shared-UUID BLE Area fusion, Music Assistant orchestration, non-Latin phonetic transliteration (`clean_proto_text()`), host-adaptive `MediaBudgetManager` image/wallpaper resizing, shared FFmpeg camera transcoding, zero-DSP `O(1)` 2-party / Area hunt-group intercom relay (+ 4-frame `N > 2` PCM mixing), live 4-tier Role-Based Access Control (RBAC), and serves the **Latter Studio** control plane.
- **The Real-Time Body (`esphome-latter-core` on ESP32):** Receives pre-digested, compact domain snapshots, `Sendspin` lossless audio, and multi-VLAN HMAC-signed local LAN media streams, rendering an immediate-mode `RGB565` touch UI directly into PSRAM framebuffers with single-writer `loopTask` safety and deterministic memory/power budgets.
- **Zero Drift via Code Generation & DAG Gates:** Python, TypeScript, and C++20 never hand-maintain parallel schemas. Single-source JSON machine contracts generate the firmware C++ headers, flash storage codecs, board trait definitions, and Studio TypeScript types at build time, enforced by Tarjan zero-cycle DAG verifiers across all three languages.

```mermaid
flowchart TB
    subgraph L1["Layer 1 · Web Control Plane (Browser / HA Companion App)"]
        STUDIO["Latter Studio (TypeScript · Stock Lit · esbuild · 62.64 KiB .br)<br/>CoreStudioStore · Metadata-Driven Settings · True-Aspect Pinned Grid & BLE Radar · Role-Scoped Views"]
    end

    subgraph L2["Layer 2 · Local Server Brain (ha-latter inside Home Assistant)"]
        BUS["Studio Endpoints (4 WS + 1 Multipart Upload · STUDIO_REV = 96)<br/>QueryBus · CommandBus · Persisted studio_role_bindings 4-Tier RBAC · Site Privacy Shield · Audit Log"]
        DOM["SiteRuntime & Functional Domain Engines<br/>Shared-UUID BLE Presence ('Voice Follows Me') · Music Assistant · Host-Adaptive MediaBudgetManager · FFmpeg Tiers · O(1) / 4-Frame CallHub"]
        COORD["Per-Device LatterCoordinator & LatterSystemHub<br/>Frozen Config Snapshots · boot_id Delta Sync · OTA-Safe Quarantine · Battery Sleep Deferral · 8 HA Platforms"]
        BUS --> DOM --> COORD
    end

    subgraph L3["Shared Contracts & Dual-Channel Local Wire (Zero Cloud / WAN)"]
        CTRL["Control Plane: Noise-Encrypted ESPHome Native API<br/>Inbound Protocol v1 Compact JSON Deltas · Outbound esphome.latter_rpc Events (<= 16 KiB) · 2-Stage wake_word_audio"]
        MEDIA["Media Data Plane: Multi-VLAN Signed LAN HTTP/WS (/api/latter/*) + Sendspin<br/>Baseline 4:2:0 JPEG Art/Wallpapers (Decoded to RGB565 on MCU), MJPEG Cameras, LPK2, 16 kHz PCM Intercom & Lossless Music"]
    end

    subgraph L4["Layer 3 & 4 · Real-Time C++20 Device OS & Silicon (esphome-latter-core)"]
        CORE["latter_core (Single-Writer loopTask Kernel & Concept hal::hal_*())<br/>SPIRAM State · PSRAM StaticTask Workers (0 ms Art Stall) · CRC-32 TLV NVS · 48->16 kHz AFE · Power/Sleep"]
        UI["latter_ui (Host-Compilable RGB565 GUI)<br/>14 Self-Contained IApp Pages + Wi-Fi AP Setup QR · 1-Pass 2-Band DirtyYBands · Physical-mm FrameHitTable"]
        BLE["latter_beacon (Raw-HCI Radio Leaf)<br/>Shared-UUID iBeacon TX + Passive Anchor Seam (320–328 B Static RAM, < 1 ms Pause/Wake)"]
        HW["5 Supported ESP32-S3 / ESP32-P4 Displays (+ 9-Geometry Desktop Host Simulation · 93.85M ASan/UBSan Checks)"]
        UI <-->|"ILatterRuntime / IUiBridge"| CORE
        CORE --> HW
        BLE --> HW
    end

    STUDIO <-->|"hass.callWS (3 dBm Wi-Fi RSSI Deadband Diffs)"| BUS
    COORD <--> CTRL <--> CORE
    DOM <--> MEDIA <--> CORE
```

---

## 2. The Four Layers in Detail

### Layer 1: Latter Studio — The Web Control Plane ([`frontend_src/`](../frontend_src/))

Latter Studio is the full-screen management and operator application mounted inside Home Assistant's sidebar (`/latter`, registered with `require_admin=False` so bound non-admin operators can access scoped views while unbound non-admin users hit a fail-closed restricted-access screen). Administrators and bound operators use Studio to configure `Sites`, `Areas`, `Devices`, `Device Groups`, pinned tile grids, photo/wallpaper libraries, BLE presence trackers, security `Policies`, and backups. → [Studio guide](studio.md) · [Studio design guide](studio-design.md)

- **Eager Shell + Lazy Controllers:** `CoreStudioStore` holds the live WebSocket subscription state (`ResourceChangeGate` with a `3 dBm` Wi-Fi RSSI deadband) while heavier domain controllers (`EntityController`, `BatchController`, `ToolsController`) and view bundles (`device-views`, `system-views`, `dialogs-bundle`, `latter-studio-mdi`) load on demand.
- **Metadata-Driven Settings Engine & Live RBAC:** One unified renderer (`renderBoundSettingRow`) reads [`studio_contract.json`](../custom_components/latter/studio_contract.json) to render controls, validation bounds, and client-derived group drift / batch comparisons across all 92 Device preferences, gating surfaces dynamically via `store.can()` and Site Privacy Shield (`!store.can("privacy.shielded")`).
- **Interactive UI Islands:** Standalone custom elements (`<latter-dialog>`, `<latter-entity-combobox>`, `<latter-sortable-list>`, `<latter-pinned-grid-editor>`, `<latter-system-presence-view>`) use modern Baseline HTML (`<dialog closedby>`, `[popover]`, `<search>`) with WCAG 2.2 AA accessibility.
- **Why `TypeScript` + Stock `Lit` + `esbuild`:** Matching Home Assistant's native `Lit` Web Component and Shadow DOM stack eliminates virtual-DOM framework bloat, inherits HA authentication and light/dark themes automatically, and keeps the eager initial load well inside an `80 KiB` Brotli budget (`62.64 KiB` / `64,146 B` `.br`).

### Layer 2: `ha-latter` Hub — The Local Server Brain ([`custom_components/latter/`](../custom_components/latter/))

`ha-latter` runs directly inside Home Assistant's Python `asyncio` event loop. Build-time static verification ([`tools/verify_ha.py`](../tools/verify_ha.py)) enforces a **zero-cycle 4-tier Directed Acyclic Graph (DAG)** using Tarjan strongly-connected-component analysis so lower tiers never import higher tiers:

1. **Tier 1 — Pure Stdlib Leaves:** Domain constants (`const.py`), declarative `SettingSpec` metadata (`setting_specs.py`), merged wire + Studio contract loaders (`protocol_specs.py`), compact JSON wire encoders (`protocol_codec.py`, featuring zero-dependency `clean_proto_text()` with an `O(1)` ASCII fast path that phonetically transliterates Cyrillic, Greek, Japanese Hiragana/Katakana, and Korean Hangul into firmware's baked Latin-1/Extended-A glyph set before UTF-8 byte-cap truncation), HKDF/HMAC PIN wrapping and brute-force lockout (`protocol_policy.py`), BLE path-loss math (`presence/ble_math.py`), table-driven input cleaners (`studio/settings_cleaners.py`), and the pure-stdlib binary loader (`mdi_pack.py`) over all 7,447 Material Design vector icons (`data/mdi_catalog.bin`).
2. **Tier 2 — Domain Engines & `SiteRuntime` ([`site_runtime.py`](../custom_components/latter/site_runtime.py)):**
   - **Shared-UUID BLE Area Presence & Sensor Fusion (`presence/`, `areas/`):** All Latter Devices in a Site share one 128-bit iBeacon UUID (`system_ble_uuid`) while `ha-latter` deterministically assigns each adopted Device a Site `u16` `major` and collision-free `u16` `minor` (`100..65534`), pushed via `latter_set_beacon_uuid(uuid, major, minor)`. Roaming Latter displays broadcast raw-HCI iBeacons observed by ESPHome `bluetooth_proxy` scanners and HA Bluetooth adapters (`3.0 dBm` BLE deadband in `ble_tracker.py`, while preserving `O(1)` single-UUID raw-HCI filtering on stationary anchor displays), fusing RSSI with mmWave, PIR, and door sensors (`binary_sensor.latter_system_<area>_occupancy`). When a roaming display (`stationary == 0`) moves between `Areas`, `areas/sync.py` updates its Home Assistant `area_id` (**Voice Follows Me**). → [Presence guide](presence.md)
   - **Music Assistant, `Sendspin` & Two-Stage Voice (`media/`):** Probes Music Assistant capabilities at connect time and syncs Now Playing state, library browse trees, queues, favorites, and synced LRC lyrics over Protocol v1 while lossless `FLAC`/`PCM` audio streams directly to the Device's `Sendspin` media player, paired with two-stage `wake_word_audio` Home Assistant server wake-word verification (silent false-wake rejection without waking the screen or ducking music).
   - **Host-Adaptive `MediaBudgetManager`, Camera Tiering & `CallHub` (`media_cache.py`, `cameras/`, `wallpapers/`, `intercom/`):** Auto-scales disjoint `video/audio/grid/image` concurrency pools from host RAM at `SiteRuntime` init (`<= 4.5 GiB` RPi 4 / HA Green: `2/2/1/2`; `<= 7.5 GiB`: `4/3/1/2`; `> 7.5 GiB` x86: `6/4/2/2`), re-encoding artwork and wallpapers into ESP32-ready baseline 4:2:0 JPEGs on executor threads (cached under `.storage/latter/wallpapers/renders/`) and sharing quantized FFmpeg RTSP camera ingests across concurrent viewers. `CallHub` routes 1:1 Device, `DoorbellBridge`, and first-to-answer Area hunt-group intercom calls (`<= 2` active participants) over a **zero-DSP `O(1)` raw-frame binary WebSocket relay**, while buffering `N > 2` multi-party mixes through a 4-frame (`80 ms`) per-sender `deque(maxlen=4)` jitter buffer.
3. **Tier 3 — Orchestration & Endpoints ([`system_hub.py`](../custom_components/latter/system_hub.py), `coordinator/`, `services/`, `http/`, `studio/`):**
   - **Per-Device `LatterCoordinator` & OTA-Safe Quarantine:** Binds strictly to each physical display's `esphome_device_id` and hardware MAC, tracks `boot_id` for delta reconnect sync, reconciles offline preference edits via `prefs_seq` + 256-bit `dirty_mask`, defers non-wake background pushes while a battery screen is off, and gates Devices reporting `proto_rev < MIN_PROTOCOL_REV` into **OTA-Safe Quarantine Mode** (suppressing incompatible `latter_push_v1` / slot pushes while keeping ESPHome `update.*` OTA, `latter_ping`, `latter_factory_reset`, `outdated_firmware` Repairs, and Studio's **Firmware update required** banner active).
   - **`CommandBus`, `QueryBus` & Live 4-Tier RBAC:** Routes all Studio state and mutations through 4 `site_id`-threaded WebSocket commands (`latter/system/{subscribe,get_state,command}` and `latter/device/command`). `_actor_from_ws_connection()` resolves HA Admins (`role="admin", site_scope="*"`) and non-admin HA users bound in persisted `studio_role_bindings` (`msp_admin`, `member`, `guest` with optional `area_scope`), enforcing `Authorizer`, Site Privacy Shield redaction, optimistic `expected_config_rev`, fail-closed `"unauthorized"` rejection for unbound users, and a persistent 200-entry `SecurityAuditStore`.
4. **Tier 4 — Integration Root & 8 Recorder-Safe HA Platforms:** Exposes screen light, screensaver switch, zero-1Hz `TIMESTAMP` timer sensors, battery, presence trackers (`_unrecorded_attributes`), and diagnostics to Home Assistant automations via a shared diff-gated entity base (`entity.py`). → [Entities](reference/entities.md) · [Services](reference/services.md)

### Layer 3: `esphome-latter-core` — The Real-Time C++20 Device OS

On the microcontroller, Latter uses **slim declarative ESPHome YAML** strictly for upstream Wi-Fi (including `ap:` captive-portal fallback), Noise-encrypted Native API, OTA, `Sendspin`, and Voice Assistant plumbing (**zero YAML `globals:` and zero YAML scripts**), while all runtime state, drivers, and graphics execute in **three zero-cycle compiled C++20 components** (→ [Firmware Architecture Deep-Dive](https://github.com/slampton/esphome-latter-core/blob/main/docs/architecture.md)):

1. **`latter_core` (Single-Writer Kernel, SPIRAM State, `StaticTask` Workers & Concept HAL):**
   - `loopTask` is the single-threaded writer of `DeviceRuntimeState` (12-byte zero-SSO `PsramString` / `PsramVector` in 8–32 MB SPIRAM) and I2C peripherals, while blocking MJPEG video (`latter_video`), Core 1 full-duplex Intercom/AEC (`latter_ic`), background JPEG art/wallpaper/snapshot decoding (`art_loader_esp`, reusing P4 HW JPEG DMA + S3 background `esp_jpeg` for **`0 ms` `loopTask` decode stalls**), and `VaAssetLoader` (`va_jazzy.lpk2`) run on dedicated PSRAM-stacked `StaticTask` threads crossing via lock-free SPSC rings or double buffers.
   - Deterministically evicts registered PSRAM caches (`evict_registered_psram_caches()`: decoded art slots, `SkyBaseCache`, `125.06 KiB` `CalendarWindowStore`, `VaAssetLoader`, Tier-1 `MdiRasterCache`) on screen-off, hibernate, low SPIRAM, or pre-OTA, and persists preferences, BLE `(uuid, major, minor)`, and cold-boot `HibernateSnapshot` v2 in CRC-32 TLV NVS blobs.
   - Talks to board peripherals (ES8311/ES7210 codecs, AXP2101 PMU, PCF85063 RTC, QMI8658 IMU, multi-touch ICs, S3 light-sleep power policy) via **6 non-polymorphic C++20 `concept` drivers** (`AudioCodecDriver`, `BatteryPmuDriver`, `RtcDriver`, `ImuDriver`, `PowerSleepDriver`, `TouchDriver` accessed via `hal::hal_*()`)—eliminating vtable overhead and compiling absent chips to `0-byte` `Null*` structs.
   - Drives a single **48 kHz full-duplex I2S audio bus** (`Sendspin` FLAC/PCM + `LatterAfeMicrophone` `48 -> 16 kHz` decimator feeding Core 1 `microWakeWord`, two-stage `wake_word_audio` Assist verification, and two-way Intercom with P4 `esp-sr` AEC+NS or S3 Tap-to-Talk `-24 dB` auto-ducking).
2. **`latter_ui` (Host-Compilable Direct-Scanline `RGB565` GUI & AP Onboarding):**
   - Implements **14 self-contained `IApp` page singletons** (`Home`, `Pinned`, `Area`, `Music`, `Cameras`, `Home Hub`, `Remote`, `Weather`, `Time`, `Clock`, `Calendar`, `Tools`, `Games`, `System`) plus a zero-heap native **Wi-Fi AP Setup QR card** so hardwired in-wall 86-box panels without `improv_ble` can be re-provisioned without removing them from the wall.
   - Renders row-major `RGB565` scanlines directly into full-frame PSRAM buffers using **1-pass 2-band `DirtyYBands`** (cutting SPI/QSPI/DSI bus bandwidth 5–12× and harnessing ESP32-P4 hardware 2D `PPA` DMA scaling/rotation) alongside a 192-region physical-millimeter `FrameHitTable` (`>= 7.0 mm` primary targets derived from panel PPI).
3. **`latter_beacon` (Raw-HCI Bluetooth Presence Leaf):**
   - Speaks raw HCI opcodes directly to the controller over `VHCI` (ESP32-S3) or `esp_hosted` SDIO (ESP32-P4 + ESP32-C6) to broadcast the Device's shared-UUID iBeacon and provide a stationary-anchor passive HCI observer seam (`236 B` 8-slot lock-free SPSC ring + EMA table; **`320 B` P4 / `328 B` S3 total static RAM, zero heap**) with **`< 1 ms` warm pause/resume transitions**—avoiding the ~40+ KB internal SRAM cost of `NimBLE` or `Bluedroid`.

### Layer 4: Capability-Driven Hardware & Desktop Host Simulation

- **Trait-Only Hardware Portability:** Core C++ and Python never branch on marketing product names or board filenames; all adaptations key off compile-time `LATTER_*` capability traits and runtime `Protocol v1` capability bits generated from schematic-verified `boards/facts/*.json` descriptors across five supported ESP32-S3 and ESP32-P4 displays. → [Porting hardware](https://github.com/slampton/esphome-latter-core/blob/main/docs/porting-hardware.md)
- **9-Geometry Desktop Host Simulation:** Because `latter_core` and `latter_ui` communicate exclusively across two narrow pure-virtual interfaces (`ILatterRuntime` [`28` methods] and `IUiBridge` [`21` methods], with zero ESP-IDF/ESPHome headers inside `include/ui_*.h` outside the thin `ui_esphome_display.h` leaf), the entire firmware UI and core state machine compile natively on desktop Linux/macOS/Windows. CI runs **`93.85M` (`93,853,337`) automated ASan/UBSan checks** (`3.23M–28.43M` per target) across **all 9 screen geometries** (`320×480` and `360×360` round up to `1280×800`, rectangular and round) plus `CORE_HOST` in seconds.

---

## 3. Shared Machine Contracts & Dual-Channel Wire Architecture

### Single-Source Shared Artifacts

| Shared Artifact | Authoritative File | Generated Consumers & Runtime Role |
| :--- | :--- | :--- |
| **Protocol v1 Wire & Pref Schema** | [`esphome-latter-core/protocol/latter_v1.json`](https://github.com/slampton/esphome-latter-core/blob/main/protocol/latter_v1.json) | `gen_protocol.py` generates firmware `latter_protocol.h`, `PersistedDevicePrefs` + NVS TLV codec (`latter_prefs_codec.h`), and `ha-latter`'s byte-identical [`protocol_v1.json`](../custom_components/latter/protocol_v1.json) (`protocol_rev = 4`, 92 Device preferences, 17 inbound push domains, 22 outbound RPCs, capability bitmask, and payload byte caps). |
| **Studio UI & Policy Contract** | [`custom_components/latter/studio_contract.json`](../custom_components/latter/studio_contract.json) | Pairs 1:1 with `protocol_v1.json` (`STUDIO_REV = 96`) to define Studio control widgets, sections, group archetypes, `studio_role_bindings`, `lan_media_base_url`, and declarative RBAC `command_policies`; [`gen_studio_schema.py`](../tools/gen_studio_schema.py) generates TypeScript definitions ([`frontend_src/src/protocol-schema.ts`](../frontend_src/src/protocol-schema.ts)). |
| **Two-Tier Vector Icons & Transliteration** | `@mdi/js` (`7,447` icons) + `clean_proto_text()` | Firmware bakes a curated **305-icon Core Pack** (**`29.7 KB`** total `.rodata` in `ui_mdi.cpp`—`27.2 KB` compressed Bezier blob + lookup tables). `ha-latter` ships all **7,447** icons in `data/mdi_catalog.bin` (pre-pushing custom entity icons into the Device's 64-slot `24 KiB` PSRAM `icon_pack` LRU cache) and transliterates non-Latin text into baked Latin-1/Extended-A glyphs. |
| **Board Hardware Facts** | `esphome-latter-core/boards/facts/*.json` | Generates `boards/*.yaml` `latter_core:` blocks, `latter_board_config.h` auto-font parity asserts, `examples/bringup/*.yaml` hardware probes, and hardware pin-map tables. |

### Why Runtime Traffic Splits Across Two Local Channels

Pushing live MJPEG camera feeds, high-resolution wallpapers, or real-time 16 kHz PCM intercom audio over the same TCP socket that carries light taps and state updates would introduce head-of-line blocking. Latter splits Device communication into two local-only channels:

1. **Control Plane — Noise-Encrypted ESPHome Native API (`0 ms` batch delay):**
   - **Hub -> Device (`latter_push_v1`, `latter_set_slots`, `latter_set_beacon_uuid`, etc.):** Pushes content-hashed Compact JSON domain snapshots directly to the Device without polluting Home Assistant's `state_changed` event bus or SQLite Recorder. Reconnects with a matching `boot_id` transmit only dirty deltas.
   - **Device -> Hub (`esphome.latter_rpc` native events):** Emits `<boot_id>:<seq>|<json>` envelopes (`<= 16 KiB`) routed in `O(1)` by `LatterRpcReceiver` against strict per-Device RPC allowlists—requiring **neither** `allow_service_calls` **nor** YAML `device_slug` substitutions, and automatically excluded from Home Assistant's SQLite Recorder to prevent flash/SSD wear. → [Device protocol](https://github.com/slampton/esphome-latter-core/blob/main/docs/device-protocol.md)
2. **Media Data Plane — Multi-VLAN HMAC-Signed LAN HTTP/WS (`/api/latter/*`) & `Sendspin`:**
   - `UrlSigner.get_lan_base_url(device_ip=...)` matches each Device's observed IPv4 against cached Home Assistant adapter `IPv4Interface` CIDRs (or an explicit Site `lan_media_base_url` override) so multi-NIC and tagged IoT-VLAN servers always emit a directly routable local LAN origin without `.local` mDNS or WAN DNS hairpin NAT.
   - Signed with constant-time RFC 5869 `HKDF-SHA256` subkeys (`"assets"` and epoch-rotatable `"privacy"`) binding the target resource, pixel dimensions, panel shape, and expiration; streams baseline 4:2:0 JPEGs (decoded in background PSRAM `StaticTask` to `RGB565` on-device), single and 2×2 MJPEG camera feeds, `va_jazzy.lpk2` animations, and full-duplex 16 kHz binary PCM16 intercom WebSockets alongside direct `Sendspin` lossless `FLAC`/`PCM` music. → [HTTP API reference](reference/http-api.md)

---

## 4. Runtime Operations, Resilience, Security & Scale Envelope

1. **ESP32 Concurrency, Memory Budgets & Power State Machine:**
   - **Concurrency & Memory:** `loopTask` owns `DeviceRuntimeState`, I2C, and `latter_ui` single-threaded, while `art_loader_esp`, `latter_video` (`8 KiB`), Core 1 `latter_ic` (`12 KiB`), `VaAssetLoader` (`6 KiB`), and Core 1 `micro_wake_word` run asynchronously with `-Wstack-usage <= 2048 B`, `CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL = 32` (S3) / `128` (P4), and deterministic `evict_registered_psram_caches()` teardown prior to sleep or OTA.
   - **Power Envelope:** Controlled by a single `latter_awake` PM lock (`hal::hal_power_sleep()`). ESP32-S3 achieves **`~5–8 mA`** connected DTIM-3 automatic light sleep (`82–87%` sleep duty, `< 300 µs` IRAM GPIO wake, `< 1 ms` BLE pause + idle VHCI teardown freeing `+49 KB` SRAM for `WIFI_PS_NONE`, `-82/-78 dBm` 2-min weak-link hold, `~2–4 mA` off-site backoff, `< 50 µA` hibernate). ESP32-P4 omits `40 MHz` XTAL DFS to protect `esp_hosted` SDIO DMA, holding fixed `CPLL` (`360/400 MHz`) with `1,000 ms` (`250 ms` touch) RISC-V `wfi` quiet pacing (`~45 mA` `Docked Only` / `~71 mA` `Always On` wake word) and IRAM-safe MIPI-DSI OTA progress (`>= 1%` steps at `500 ms` DSI / `250 ms` SPI/QSPI).
2. **Offline Autonomy, HA Restart Recovery & Rolling System Upgrades:**
   - **Offline & HA Restarts (`30–90 s`):** Displays keep time via `PCF85063`/local RTC, ring local alarms and multi-slot timers autonomously, hydrate cold boots from `HibernateSnapshot` v2, show an `Offline` pill after `8 s`, back off off-site Wi-Fi scans (`15 s -> 60 s -> 300 s`), and display a native Wi-Fi AP Setup QR card on `ap:` fallback. Reconnects sync delta hashes by `boot_id` and reconcile queued Studio edits against on-device tweaks via `prefs_seq` + 256-bit `dirty_mask`.
   - **Protocol Skew & Quarantine:** When `on_api_client_synced()` -> `device_hello` reports `proto_rev < MIN_PROTOCOL_REV`, `LatterCoordinator` engages **OTA-Safe Quarantine Mode** until ESPHome `update.*` OTA completes. Post-`v1.0`, `min_protocol_rev` remains frozen across additive minor releases so spare battery Devices waking after months in storage sync cleanly.
3. **Cryptographic Key Hierarchy & Honest LAN HTTP Threat Model:**
   - **Two Root Secrets:** (1) ESPHome's 32-byte **Noise PSK** encrypts the Native API control plane and derives per-boot `HKDF-SHA256` (`boot_id` salt) keys for `v1:` HMAC-wrapped PIN transport (verified against PBKDF2 hashes + persisted `PinLockoutTracker`); (2) Site 32-byte `hmac_secret` derives `"assets"` (48 h day-bucketed static media) and rotatable `"privacy"` (`privacy_subkey_epoch`, short-TTL cameras, `600 s` Studio previews, and intercom WS) subkeys.
   - **LAN Threat Boundary & Reverse-Proxy TLS:** Scoped HMAC capability URLs + fail-closed RFC1918/loopback client checks (`is_private_or_loopback_client`) enforce *authorization*, while `/api/latter/*` intentionally uses *cleartext LAN HTTP/WS* on local/IoT VLANs to save 3× ~40 KB internal-SRAM mbedTLS buffers on ESP32-S3 and avoid WAN DNS hairpin dependencies. Deployments requiring HTTPS terminate external TLS on a reverse proxy (Nginx/Caddy/Cloudflare) while keeping local LAN HTTP open on Home Assistant port 8123 (or configuring `lan_media_base_url`).
4. **Reference Server Scale Envelope (Raspberry Pi 4 / HA Green vs. x86):**
   - Host-adaptive `MediaBudgetManager` pools (`2/2/1/2` on `<= 4.5 GiB` SBCs up to `6/4/2/2` on `> 7.5 GiB` hosts), shared ref-counted FFmpeg camera ingests, executor JPEG disk caching, zero-DSP `O(1)` 2-party intercom relay, `esphome.latter_rpc` & `_unrecorded_attributes` SQLite Recorder exclusions, and `O(1)` BLE matchers comfortably sustain **`5–15` displays + `20+` BLE proxies** on a 4 GB Raspberry Pi 4 / HA Green and **`50+` displays** on x86 mini-PCs.

---

## 5. Technology Choices, Why They Win & Engineering Mitigations

| Layer | Technology Choice | Common Alternative | Why Latter's Choice Wins | Known Tradeoff & Engineering Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **Studio Web UI** | `TypeScript` (`ES2023`) + stock `Lit` + `esbuild` | React / Vue SPA + Vite / Webpack | Matches Home Assistant's native Web Component & Shadow DOM stack; inherits HA themes/auth at `62.64 KiB .br`. | HA Core lacks native per-Area RBAC -> mitigated by persisted `studio_role_bindings`, live `_actor_from_ws_connection()` gating, and fail-closed `Authorizer`. |
| **Server Middleware** | In-process HA Integration (`Python asyncio`) | External Docker Add-on + MQTT Broker | One-click install with zero external brokers; direct in-memory access to HA state, `Areas`, Music Assistant, and Native API. | Shares HA `asyncio` loop & restarts -> mitigated by host-adaptive `MediaBudgetManager` RAM tiers, executor JPEG pools, `O(1)` 2-party PCM relay, and `boot_id` delta sync. |
| **Firmware Foundation** | `ESPHome` + `ESP-IDF 6.1+` + `C++20` (thin YAML) | Pure Arduino C++ or monolithic YAML scripts | Retains ESPHome's Noise API, OTA, `Sendspin`, and Assist plumbing while keeping 100% of OS/UI logic in cycle-checked C++20. | Stock `online_image` decoded synchronously on `loopTask` (35–95 ms) -> mitigated by PSRAM `StaticTask` `art_loader_esp` (P4 HW JPEG DMA + S3 background SW decode, `0 ms` stall). |
| **On-Device Graphics** | Custom immediate-mode `RGB565` scanlines + `DirtyYBands` | LVGL retained widget trees | Zero widget-tree heap churn, contiguous `2px` partial DMA flushes, P4 `PPA` acceleration, and physical-mm (`PPI`) touch sizing. | Latin-scoped bitmap fonts & 2-band union on `>= 3` vertical anims -> mitigated by `clean_proto_text()` Cyrillic/Greek/Kana/Hangul transliteration & `93.85M` host ASan/UBSan checks. |
| **Hardware Drivers** | Non-polymorphic C++20 `concept` drivers (`hal::hal_*()`) | Virtual C++ HAL classes or `#ifdef` sprawl | Zero vtable overhead (`!is_polymorphic_v`), strict typed `drivers:` I2C safety, and `0-byte` `Null*` elimination for absent chips. | Compile-time binding per SKU -> mitigated by `boards/facts/*.json` codegen, C++20 trait-matrix CI checks, and `-Wstack-usage <= 2048 B` enforcement. |
| **BLE Presence Radio** | Raw-HCI `latter_beacon` (`VHCI` / `esp_hosted`) | Full `NimBLE` or `Bluedroid` host stack | Uses `320–328 B` static RAM instead of ~40+ KB internal SRAM and pauses/resumes in `< 1 ms` for S3 light sleep & Wi-Fi coex. | Forfeits `improv_ble` & active GATT proxying -> mitigated by ESP Web Tools, Wi-Fi AP fallback + native Setup QR card on 86-box panels, shared Site UUID, and external `bluetooth_proxy` nodes. |
| **Cross-Stack Sync** | Single-source JSON codegen + Split Control/Media wire | Hand-maintained REST payloads / single socket | Eliminates schema drift across Python, TypeScript, and C++20 while preventing heavy media from lagging interactive taps. | Cleartext LAN HTTP & version skew -> mitigated by short-TTL `HKDF-SHA256` capability URLs, RFC1918 IP guard, multi-VLAN CIDR matching, reverse-proxy TLS, and OTA-Safe Quarantine Mode. |
