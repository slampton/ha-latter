# Latter System Architecture

Latter is a two-repository local smart-display and Bluetooth Area-presence platform for Home Assistant (`ha-latter` + [`esphome-latter-core`](https://github.com/slampton/esphome-latter-core)). Every supported ESP32-S3 and ESP32-P4 touch display runs the **exact same compiled C++20 companion OS**, while all entity curation, media transcoding, discrete Area BLE presence, security policies, and visual configuration live in Home Assistant and **Latter Studio**.

---

## 1. Architectural Philosophy: Smart Local Brain, Deterministic Real-Time Body

Microcontrollers (`ESP32-S3` with 8 MB PSRAM and `ESP32-P4` with 32 MB PSRAM + `ESP32-C6` radio) excel at **instant boot, sub-millisecond battery light-sleep wakeups, 60 fps touch input, real-time 48 kHz audio/wake-word processing, and raw Bluetooth radio scanning**. Conversely, microcontrollers are poorly suited to parsing large Home Assistant entity graphs, transcoding 4K RTSP security cameras, resizing progressive JPEGs/WebPs, managing TLS certificates, or running heavy retained-mode GUI object trees.

Latter divides responsibilities cleanly across that hardware boundary with **zero cloud dependencies**:

- **The Local Brain (`ha-latter` on Home Assistant):** Performs all heavy state indexing, entity curation, BLE Area triangulation, Music Assistant orchestration, image/wallpaper resizing, shared FFmpeg camera transcoding, 20 ms multi-party intercom mixing, Role-Based Access Control (RBAC), and serves the **Latter Studio** control plane.
- **The Real-Time Body (`esphome-latter-core` on ESP32):** Receives pre-digested, compact domain snapshots and HMAC-signed local LAN media streams, rendering an immediate-mode `RGB565` touch UI directly into PSRAM framebuffers with deterministic memory and power budgets.
- **Zero Drift via Code Generation:** Python, TypeScript, and C++20 never hand-maintain parallel schemas. Single-source JSON machine contracts generate the firmware C++ headers, flash storage codecs, board trait definitions, and Studio TypeScript types at build time.

```mermaid
flowchart TB
    subgraph L1["Layer 1 · Web Control Plane (Browser / HA Companion App)"]
        STUDIO["Latter Studio (TypeScript · Stock Lit · esbuild)<br/>CoreStudioStore · Metadata-Driven Settings · Visual Pinned Grid & BLE Radar"]
    end

    subgraph L2["Layer 2 · Local Server Brain (ha-latter inside Home Assistant)"]
        BUS["Studio Endpoints (4 WS + 1 Multipart Upload)<br/>QueryBus · CommandBus · 4-Tier RBAC · Site Privacy Shield · Audit Log"]
        DOM["SiteRuntime & Functional Domain Engines<br/>BLE Area Presence ('Voice Follows Me') · Music Assistant · FFmpeg Camera Tiers · 20 ms Intercom Mixer"]
        COORD["Per-Device LatterCoordinator & LatterSystemHub<br/>Frozen Config Snapshots · boot_id Delta Sync · Battery Sleep Push Deferral · 8 HA Entity Platforms"]
        BUS --> DOM --> COORD
    end

    subgraph L3["Shared Contracts & Dual-Channel Local Wire (Zero Cloud / WAN)"]
        CTRL["Control Plane: Noise-Encrypted ESPHome Native API<br/>Inbound Protocol v1 Compact JSON Deltas · Outbound esphome.latter_rpc Events (<= 16 KB)"]
        MEDIA["Media Data Plane: HMAC-Signed LAN HTTP & Binary WS (/api/latter/*)<br/>Baseline RGB565/JPEG Art, Wallpapers, Camera Streams, LPK2 Animations & 16 kHz PCM Intercom"]
    end

    subgraph L4["Layer 3 & 4 · Real-Time C++20 Device OS & Silicon (esphome-latter-core)"]
        CORE["latter_core (OS Kernel & Concept HAL)<br/>SPIRAM State · CRC-32 TLV NVS · 48->16 kHz AFE Audio · Power/Sleep"]
        UI["latter_ui (Host-Compilable RGB565 GUI)<br/>14 Self-Contained IApp Pages · 1-Pass 2-Band DirtyYBands · Physical-mm FrameHitTable"]
        BLE["latter_beacon (Raw-HCI Radio Leaf)<br/>iBeacon TX + Passive BLE Observer (< 320 B RAM, < 1 ms Sleep/Wake)"]
        HW["5 Supported ESP32-S3 / ESP32-P4 Displays (+ 9-Geometry Desktop Host Simulation)"]
        UI <-->|"ILatterRuntime / IUiBridge"| CORE
        CORE --> HW
        BLE --> HW
    end

    STUDIO <-->|"hass.callWS (Live State Diffs)"| BUS
    COORD <--> CTRL <--> CORE
    DOM <--> MEDIA <--> CORE
```

---

## 2. The Four Layers in Detail

### Layer 1: Latter Studio — The Web Control Plane ([`frontend_src/`](../frontend_src/))

Latter Studio is the full-screen management application mounted inside Home Assistant's sidebar (`/latter`). Administrators and authorized operators use Studio to configure `Sites`, `Areas`, `Devices`, `Device Groups`, pinned tile grids, photo/wallpaper libraries, BLE presence trackers, security `Policies`, and backups. → [Studio guide](studio.md) · [Studio design guide](studio-design.md)

- **Eager Shell + Lazy Controllers:** `CoreStudioStore` holds the live WebSocket subscription state while heavier domain controllers (`EntityController`, `BatchController`, `ToolsController`) and view bundles (`device-views`, `system-views`, `dialogs-bundle`, `latter-studio-mdi`) load on demand.
- **Metadata-Driven Settings Engine:** Rather than hand-authoring separate forms for 90+ Device preferences, one unified renderer (`renderBoundSettingRow`) reads [`studio_contract.json`](../custom_components/latter/studio_contract.json) to render controls, validation bounds, and client-derived group drift / batch comparisons automatically.
- **Interactive UI Islands:** Standalone custom elements (`<latter-dialog>`, `<latter-entity-combobox>`, `<latter-sortable-list>`, `<latter-pinned-grid-editor>`, `<latter-system-presence-view>`) use modern Baseline HTML (`<dialog closedby>`, `[popover]`, `<search>`) with WCAG 2.2 AA accessibility.
- **Why `TypeScript` + Stock `Lit` + `esbuild`:** Home Assistant's own frontend is built on `Lit` Web Components and Shadow DOM CSS variables. Matching HA's native stack eliminates virtual-DOM framework bloat, inherits HA authentication and light/dark themes automatically, and keeps the eager initial load well inside an `80 KB` Brotli budget (`~62 KB .br`) for instant startup over remote mobile tunnels.

### Layer 2: `ha-latter` Hub — The Local Server Brain ([`custom_components/latter/`](../custom_components/latter/))

`ha-latter` runs directly inside Home Assistant's Python `asyncio` event loop. Build-time static verification ([`tools/verify_ha.py`](../tools/verify_ha.py)) enforces a **zero-cycle 4-tier Directed Acyclic Graph (DAG)** using Tarjan strongly-connected-component analysis so lower tiers never import higher tiers:

1. **Tier 1 — Pure Stdlib Leaves:** Domain constants (`const.py`), declarative `SettingSpec` metadata (`setting_specs.py`), merged wire + Studio contract loaders (`protocol_specs.py`), compact JSON wire encoders (`protocol_codec.py`), HKDF/HMAC PIN wrapping and brute-force lockout (`protocol_policy.py`), BLE path-loss math (`presence/ble_math.py`), table-driven input cleaners (`studio/settings_cleaners.py`), and the lazy binary loader (`mdi_pack.py`) over all 7,447 Material Design vector icons (`data/mdi_catalog.bin`).
2. **Tier 2 — Domain Engines & `SiteRuntime` ([`site_runtime.py`](../custom_components/latter/site_runtime.py)):**
   - **BLE Area Presence & Sensor Fusion (`presence/`, `areas/`):** Fuses RSSI telemetry from Latter displays and ESPHome Bluetooth proxies with mmWave, PIR, and door sensors (`binary_sensor.latter_system_<area>_occupancy`). When a roaming display (`stationary == 0`) moves between `Areas`, `areas/sync.py` updates its Home Assistant `area_id` (**Voice Follows Me**) so voice commands target the active `Area`. → [Presence guide](presence.md)
   - **Music Assistant & Media (`media/`):** Probes Music Assistant capabilities at connect time, syncs Now Playing state, library browse trees, queues, and synced LRC lyrics, and coordinates TTS announcements.
   - **Camera Tiering, Wallpapers & Multi-Party Intercom (`cameras/`, `wallpapers/`, `intercom/`):** Re-encodes artwork and wallpapers into ESP32-ready baseline 4:2:0 JPEGs (with circular masks for round AMOLEDs) inside disjoint concurrency pools (`MediaBudgetManager`), shares quantized FFmpeg RTSP camera ingests across concurrent viewers, and sums 20 ms 16 kHz PCM audio across Device, Area, and Doorbell intercom sessions (`CallHub` + `DoorbellBridge`).
3. **Tier 3 — Orchestration & Endpoints ([`system_hub.py`](../custom_components/latter/system_hub.py), `coordinator/`, `services/`, `http/`, `studio/`):**
   - **Per-Device `LatterCoordinator`:** Binds strictly to each physical display's `esphome_device_id` and hardware MAC, tracks its `boot_id` for delta reconnect sync, queues offline preference edits safely while battery Devices sleep, and defers non-wake background pushes while a battery screen is off.
   - **`CommandBus`, `QueryBus` & Security Governance:** Routes all Studio state and mutations through 4 `site_id`-threaded WebSocket commands (`latter/system/{subscribe,get_state,command}` and `latter/device/command`), enforcing 4-tier RBAC (`ActorRole`), Site Privacy Shield redaction, optimistic `expected_config_rev` conflict checks, and a persistent 200-entry `SecurityAuditStore`.
4. **Tier 4 — Integration Root & 8 HA Entity Platforms:** Exposes screen light, screensaver switch, timers, battery, presence trackers, and diagnostics back to Home Assistant automations via a shared diff-gated entity base (`entity.py`). → [Entities](reference/entities.md) · [Services](reference/services.md)

### Layer 3: `esphome-latter-core` — The Real-Time C++20 Device OS

On the microcontroller, Latter uses **slim declarative ESPHome YAML** strictly for upstream Wi-Fi, Noise-encrypted Native API, OTA, and Voice Assistant plumbing (**zero YAML `globals:` and zero YAML scripts**), while all runtime state, drivers, and graphics execute in **three zero-cycle compiled C++20 components** (→ [Firmware Architecture Deep-Dive](https://github.com/slampton/esphome-latter-core/blob/main/docs/architecture.md)):

1. **`latter_core` (OS Kernel, SPIRAM State, Audio & C++20 Concept HAL):**
   - Stores dynamic strings and catalogs in zero-SSO `PsramString` and `PsramVector` containers backed by external 8–32 MB SPIRAM so internal SRAM never fragments; lazily allocates heavy caches (`125 KB` calendar window, streamed `va_jazzy.lpk2` animations) only while active and evicts them on screen-off, hibernate, or OTA.
   - Persists preferences and cold-boot hibernate snapshots in flash (`NVS`) as CRC-32-verified versioned Tag-Length-Value (`TLV`) blobs.
   - Talks to board peripherals (ES8311/ES7210 audio codecs, AXP2101 PMU, PCF85063 RTC, QMI8658 IMU, multi-touch ICs, S3 light-sleep power policy) via **non-polymorphic C++20 `concept` drivers** (`HalDrivers`)—eliminating virtual call overhead and compiling absent chips down to `0-byte` `Null*` structs.
   - Drives a single **48 kHz full-duplex I2S audio bus** where `LatterAfeMicrophone` decimates `48 -> 16 kHz` cleanly to feed simultaneous on-device `microWakeWord`, Home Assistant Assist, and two-way Intercom (with on-device `esp-sr` acoustic echo cancellation on ESP32-P4 and Tap-to-Talk auto-ducking on ESP32-S3).
2. **`latter_ui` (Host-Compilable Direct-Scanline `RGB565` GUI):**
   - Implements **14 self-contained `IApp` page singletons** (`Home`, `Pinned`, `Area`, `Music`, `Cameras`, `Home Hub`, `Remote`, `Weather`, `Time`, `Clock`, `Calendar`, `Tools`, `Games`, `System`) that each own their rendering, state-hash revision, and `HitOutcome` touch/gesture handlers.
   - Renders row-major `RGB565` scanlines directly into full-frame PSRAM buffers using **1-pass 2-band `DirtyYBands`** (redrawing only up to two `2px`-aligned changed horizontal strips per frame, cutting SPI/QSPI/DSI bus bandwidth 5–12× and harnessing ESP32-P4 hardware 2D `PPA` DMA scaling/rotation) alongside a 192-region physical-millimeter `FrameHitTable` (`>= 7.0 mm` primary targets derived from panel PPI).
3. **`latter_beacon` (Raw-HCI Bluetooth Presence Leaf):**
   - Speaks raw HCI opcodes directly to the controller over `VHCI` (ESP32-S3) or `esp32_hosted` SDIO (ESP32-P4 + ESP32-C6) to broadcast the Device's iBeacon and passively observe nearby BLE advertisements in **`< 320 bytes` of RAM** with **`< 1 ms` warm pause/resume transitions**—completely avoiding the tens of kilobytes of internal SRAM consumed by a full `NimBLE` or `Bluedroid` host stack.

### Layer 4: Capability-Driven Hardware & Desktop Host Simulation

- **Trait-Only Hardware Portability:** Core C++ and Python never branch on marketing product names or board filenames; all adaptations key off compile-time `LATTER_*` capability traits and runtime `Protocol v1` capability bits generated from schematic-verified `boards/facts/*.json` descriptors across five supported ESP32-S3 and ESP32-P4 displays. → [Porting hardware](https://github.com/slampton/esphome-latter-core/blob/main/docs/porting-hardware.md)
- **9-Geometry Desktop Host Simulation:** Because `latter_core` and `latter_ui` communicate exclusively across two narrow pure-virtual interfaces (`ILatterRuntime` and `IUiBridge`, with zero ESP-IDF/ESPHome headers inside `include/ui_*.h` outside the thin `ui_esphome_display.h` leaf), the entire firmware UI and core state machine compile natively on desktop Linux/macOS/Windows. CI runs millions of automated layout, touch-target, and pixel invariants across **9 screen geometries** (`240×284` up to `1280×800`, rectangular and round) under AddressSanitizer and UndefinedBehaviorSanitizer in seconds.

---

## 3. Shared Machine Contracts & Dual-Channel Wire Architecture

### Single-Source Shared Artifacts

| Shared Artifact | Authoritative File | Generated Consumers & Runtime Role |
| :--- | :--- | :--- |
| **Protocol v1 Wire & Pref Schema** | [`esphome-latter-core/protocol/latter_v1.json`](https://github.com/slampton/esphome-latter-core/blob/main/protocol/latter_v1.json) | `gen_protocol.py` generates firmware `latter_protocol.h`, `PersistedDevicePrefs` + NVS TLV codec (`latter_prefs_codec.h`), and `ha-latter`'s byte-identical [`protocol_v1.json`](../custom_components/latter/protocol_v1.json) covering all 91 Device preferences, inbound push domains, outbound RPCs, capability bits, and payload limits. |
| **Studio UI & Policy Contract** | [`custom_components/latter/studio_contract.json`](../custom_components/latter/studio_contract.json) | Pairs 1:1 with `protocol_v1.json` to define Studio control widgets, sections, group archetypes, and declarative RBAC `command_policies`; [`gen_studio_schema.py`](../tools/gen_studio_schema.py) generates TypeScript definitions (`frontend_src/src/types/protocol-schema.ts`). |
| **Two-Tier Vector Icon Catalog** | `@mdi/js` (`7,447` icons) | Firmware bakes a curated **305-icon Core Pack** (`27.2 KB` compressed Bezier bytecode in `.rodata` Flash). `ha-latter` ships all **7,447** icons in `data/mdi_catalog.bin` and dynamically pre-pushes any non-core entity icon into the Device's 64-slot PSRAM `icon_pack` LRU cache before referencing it. |
| **Board Hardware Facts** | `esphome-latter-core/boards/facts/*.json` | Generates `boards/*.yaml` `latter_core:` blocks, `examples/bringup/*.yaml` hardware probes, and hardware pin-map documentation tables. |

### Why Runtime Traffic Splits Across Two Local Channels

Pushing live MJPEG camera feeds, high-resolution wallpapers, or real-time 16 kHz PCM intercom audio over the same TCP socket that carries light taps and state updates would introduce head-of-line blocking. Latter splits Device communication into two local-only channels:

1. **Control Plane — Noise-Encrypted ESPHome Native API (`0 ms` batch delay):**
   - **Hub -> Device (`latter_push_v1`, `latter_set_slots`, `latter_device_command`, etc.):** Pushes content-hashed Compact JSON domain snapshots directly to the Device without polluting Home Assistant's `state_changed` event bus or SQLite Recorder. Reconnects with a matching `boot_id` transmit only dirty deltas.
   - **Device -> Hub (`esphome.latter_rpc` native events):** Emits `<boot_id>:<seq>|<json>` envelopes (`<= 16 KB`) routed in `O(1)` by `LatterRpcReceiver` against strict per-Device RPC allowlists—requiring **neither** `allow_service_calls` **nor** YAML `device_slug` substitutions, and automatically excluded from Home Assistant's SQLite Recorder to prevent flash/SSD wear. → [Device protocol](https://github.com/slampton/esphome-latter-core/blob/main/docs/device-protocol.md)
2. **Media Data Plane — HMAC-Signed Zero-WAN LAN HTTP & Binary WebSockets (`/api/latter/*`):**
   - Every media URL is served over Home Assistant's numeric LAN IPv4 (avoiding ESP-IDF `.local` mDNS limitations) and signed with constant-time `HKDF-SHA256` subkeys (`"assets"` and epoch-rotatable `"privacy"`) binding the exact target resource, pixel dimensions, panel shape, and expiration.
   - Carries baseline 4:2:0 JPEG wallpapers/artwork, single and 2×2 MJPEG camera streams, on-demand `va_jazzy.lpk2` vector animation packs, and full-duplex 16 kHz binary PCM16 intercom WebSockets with **zero cloud or WAN traffic**. → [HTTP API reference](reference/http-api.md)

---

## 4. Technology Choices & Engineering Rationale

| Layer | Technology Choice | Common Alternative | Why Latter's Choice Wins |
| :--- | :--- | :--- | :--- |
| **Studio Web UI** | `TypeScript` (`ES2023`) + stock `Lit` + `esbuild` | React / Vue SPA + Vite / Webpack | Matches Home Assistant's native Web Component & Shadow DOM architecture; inherits HA themes/auth automatically and ships an `~62 KB` Brotli eager bundle instead of a heavy SPA runtime. |
| **Server Middleware** | In-process HA Integration (`Python asyncio`) | External Docker Add-on + MQTT Broker | One-click Marketplace install with zero external brokers; direct in-memory access to HA entities, `Areas`, user RBAC, Music Assistant, and Native API connections. |
| **Firmware Foundation** | `ESPHome` + `ESP-IDF 6.1+` + `C++20` (thin declarative YAML) | Pure Arduino C++ or monolithic YAML scripts | Retains ESPHome's encrypted Native API, OTA, and Assist ecosystem while moving 100% of state, HAL, and UI logic into type-checked, cycle-verified, host-testable C++20. |
| **On-Device Graphics** | Custom immediate-mode `RGB565` scanlines + `DirtyYBands` | LVGL retained widget trees | Zero per-widget heap allocations or fragmentation, contiguous `2px`-aligned partial DMA band flushes, hardware P4 `PPA` integration, and isotropic physical-mm (`PPI`) layouts across round and rectangular screens. |
| **Hardware Drivers** | Non-polymorphic C++20 `concept` drivers (`HalDrivers`) | Deep virtual C++ HAL hierarchies or `#ifdef` spaghetti | Zero vtable dispatch overhead, strict typed `drivers:` I2C bus safety, and `0-byte` compile-time elimination (`Null*`) for absent peripherals. |
| **BLE Presence Radio** | Raw-HCI `latter_beacon` (`VHCI` / `esp32_hosted`) | Full `NimBLE` or `Bluedroid` host stack | Uses `< 320 B` of RAM instead of tens of kilobytes of internal SRAM and pauses/resumes in `< 1 ms` so battery light-sleep and weak-Wi-Fi coexistence never stall. |
| **Cross-Stack Sync** | Single-source JSON codegen + Split Control/Media wire | Hand-maintained REST payloads / single socket | Eliminates schema drift across Python, TypeScript, and C++20 while keeping heavy video/audio streams from blocking interactive UI taps. |
