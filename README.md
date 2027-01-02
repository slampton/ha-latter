# Latter

Turnkey Home Assistant integration and **Latter Studio** control plane for ESPHome touch displays, wearables, couch remotes, and Bluetooth Area presence.

<!-- ha-marketplace:exclude-start -->
[![Validate](https://github.com/slampton/ha-latter/actions/workflows/validate.yml/badge.svg)](https://github.com/slampton/ha-latter/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/slampton/ha-latter)](https://github.com/slampton/ha-latter/releases)
[![Home Assistant 2026.12+](https://img.shields.io/badge/Home%20Assistant-2026.12%2B-41BDF5)](https://www.home-assistant.io)
[![License](https://img.shields.io/badge/License-Apache%202.0-green.svg)](LICENSE)
<!-- ha-marketplace:exclude-end -->

Most ESPHome display projects hardcode entity IDs into YAML or focus on a single screen. Renaming a light, switching a speaker, or carrying a display into another Area means editing YAML and reflashing. Latter keeps that configuration in Home Assistant instead: flash once from your browser, configure everything live in **Latter Studio**, and let every device adapt automatically to the Area it is in.

| Repository | Runs on | Responsibility |
| :--- | :--- | :--- |
| **ha-latter** *(this repo)* | Home Assistant | Integration and **Latter Studio**: live entity mapping, visual tile-grid editor, BLE Area presence & sensor fusion, signed local media proxy, and 7 public `latter.*` actions. |
| **[esphome-latter-core](https://github.com/slampton/esphome-latter-core)** | ESP32-P4 / ESP32-S3 | Compiled C++20 companion OS for five Waveshare touch displays, [Web Installer](https://slampton.github.io/esphome-latter-core/), and board-porting catalog. |

You need both repos for the touch displays. If you only want BLE Area presence and occupancy fusion from the Bluetooth proxies, phones, watches, and beacons you already own, `ha-latter` works standalone with **zero displays** configured.

---

## Get Started in Minutes

Already own a Waveshare 4" ESP32-P4 panel (`ESP32-P4-86-Panel-ETH-2RO` or `WIFI6-Touch-LCD-4B`) from another project? **Desk Assistant** is the fastest board to flash and try out—and the four handheld/wearable boards below run the exact same firmware if you want roaming voice, music, and Area presence *(or skip to Step 3 for standalone BLE presence with zero displays)*:

| Device | Waveshare Hardware | Display | Best For |
| :--- | :--- | :--- | :--- |
| **Desk Assistant** *(recommended first board)* | [Waveshare ESP32-P4-86-Panel-ETH-2RO / WIFI6-Touch-LCD-4B][ws-p4-desk] | 4.0" IPS, 720×720 | Always-on desk or wall panel with sharp HD typography and wake word on by default |
| **Remote Assistant** | [Waveshare ESP32-P4-WIFI6-Touch-LCD-3.5][ws-p4-35] | 3.5" IPS, 320×480 | Fast P4 handheld couch remote for TVs, AV receivers, and whole-home control |
| **Mobile Assistant** | [Waveshare ESP32-S3-Touch-AMOLED-2.16][ws-216] | 2.16" square AMOLED, 480×480 | Roaming handheld with extra space for album art, sliders, and browsing |
| **Pocket Assistant** | [Waveshare ESP32-S3-Touch-AMOLED-1.75C][ws-175c] | 1.75" round AMOLED, 466×466 | Compact round handheld for carrying Area to Area; voice and music |
| **Wrist Assist** | [Waveshare ESP32-S3-Touch-AMOLED-2.06][ws-206] | 2.06" watch AMOLED, 410×502 | Wearable timers, alarms, Assist, and per-person BLE presence |

<sub>Hardware links above are Waveshare affiliate links—completely optional, and buying through them helps cover hardware bring-up costs at no extra cost to you. Both `ESP32-P4-86-Panel-ETH-2RO` and `ESP32-P4-WIFI6-Touch-LCD-4B` share the same validated mainboard; the Web Installer includes an upfront `rev1` / `rev3` silicon selector for Desk Assistant. These five boards are a starting point—see [Porting hardware](https://github.com/slampton/esphome-latter-core/blob/main/docs/porting-hardware.md) to bring up other ESP32-S3 or ESP32-P4 displays.</sub>

1. **Flash from your browser (~2 minutes):** Connect your board over USB-C, open the **[Latter Web Installer](https://slampton.github.io/esphome-latter-core/)**, pick your board, flash, and enter Wi-Fi credentials over the same USB cable (Improv Serial)—or compile locally in ESPHome Device Builder. → [Flashing guide](https://github.com/slampton/esphome-latter-core/blob/main/docs/flashing.md)
2. **Add the ESPHome device in Home Assistant:** Accept **Discovered: ESPHome** and leave *"Allow the device to perform Home Assistant actions"* **off**.
3. **Install Latter (`Home Assistant 2026.12+`):** Open **Settings → Marketplace → ⋮ → Custom repositories**, add `https://github.com/slampton/ha-latter` as **Integration**, and install **Latter**. (New Marketplace installs load immediately; restart Home Assistant after future updates.)
4. **Accept discovery & open Latter Studio:** Click **Add** on **Discovered: Latter** under **Settings → Devices & Services** (or **Add Integration → Latter** with no display selected for standalone BLE presence), then open **Latter** in the sidebar to map entities, tile grids, speakers, cameras, and themes live. → [Full walkthrough](docs/getting-started.md)

---

## What It Does

| Capability | Highlights |
| :--- | :--- |
| **Visual Tile-Grid & Kiosk Mode** | Design up to **32 custom-titled pages** in **Studio → Interface → Pinned** inside a true-aspect device-bezel canvas (`2×3` / `3×3` / `4×3`, `1×1`–`4×3` spans, live sensor/entity value readouts, read-only sensors, `Page jump` subpages, long-press / `Open controls` entity inspector, custom `#RRGGBB` tile accents, cross-page drag, and 1-click **Copy layout** between Devices), and optionally disable the Home screen for a locked **Single-App Kiosk** on Pinned, Cameras, Clock, or Music—zero YAML |
| **BLE Area Presence & Sensor Fusion** | Tracks Latter displays, Android phones (1-click Companion App BLE Transmitter discovery), iPhones & Apple Watches (`Private BLE Device` with 0 ms RPA rotation), and local tags via your existing Bluetooth proxies. Moves roaming handhelds' HA Area (**Voice Follows Me**), fuses BLE with mmWave/PIR/door sensors (`binary_sensor.latter_system_<area>_occupancy`), applies a `6.0 dB` cross-floor penalty, and resolves proxy-less Areas via multi-spot signatures → [Presence & Bermuda comparison](docs/presence.md) |
| **Music Assistant** | 4-slot mode bar (**Now Playing**, 8-category **Library** with Recently Played & Play Shuffled, **Track** with queue, album tracks, artist/album bios & direct tap-to-seek synced LRC/plain **Lyrics**, and anchored **Volume** popover with AV-receiver overrides, plus a **Speakers** switcher with grouping & one-tap queue transfer) |
| **Dynamic Area Control** | Scenes, lights (brightness, HSV color wheel, 2000–6500 K temperature), blinds/curtains, fans, switches, climate, and media—filtered automatically to entities in the active Area |
| **5-Tab Home Hub & PIN Policies** | Whole-home **Alarm**, **Intercom** (two-way Device/Area **Call** + **Broadcast** `Speak` inline STT & Quick Phrases), **Thermostat**, **Entry & Garage**, and **Vacuum**. Alarm codes pass straight through to HA (`alarm_caps`), while per-Device **Perimeter Security Policies** (`Auto`, `Allow`, `Require PIN`, `Block`) and **On-device Settings Access** (`Open`, `Require PIN`, `Studio Only`) guard locks, garages, code-less alarms, and Settings with session-key-wrapped PINs and brute-force lockout |
| **Live Cameras & Two-Way Doorbell Audio** | **Grid** (2×2 live MJPEG), **Single**, **Carousel**, and optional **Pinned** fixed monitor tab, plus auto-detected doorbell ring popups with unified `16 kHz` two-way audio (full-duplex on-device AEC on ESP32-P4, Tap-to-Talk + auto-ducking on ESP32-S3, FFmpeg noise-reduced downlink, and `go2rtc` / `media_player` talkback), custom quick replies, and PIN-gated unlock |
| **TV / AV Remote + Voice Dictation** | Tactile zero-latency D-pad with hold-to-repeat, capability-aware volume slider, power across up to 64 active TVs/streamers/AVRs per device, and on-device **voice-to-text dictation** directly into TV search boxes (Android TV, Fire TV, Apple TV, Roku, webOS, Kodi) |
| **Time, Calendar & Alarms** | 4-tab **Calendar** (`Overview`, `Day`, `Week`, `Month` + local create/delete), custom-labeled World Clocks, local timers, stopwatch, and 0–6 recurring NVS alarms synced two-way with Studio |
| **Latter Studio** | Admin-only sidebar panel styled natively for Home Assistant (light & dark themes) where every edit saves live and queues safely for hibernating battery Devices: shared entities, **Photos** library (7 built-in presets, 15 MB crop-staged uploads, `/media` folder import), **Device groups** & staged **Batch controls**, live WebSocket BLE & ambient-light calibration, JSON backup/restore, and per-Device views aligned 1:1 with on-device **Settings** → [Studio guide](docs/studio.md) |

![Latter Studio — System Overview](docs/media/studio-system-overview.png)

---

## Under the Hood

```mermaid
flowchart LR
    DEV["ESP32-P4 / S3 Display<br/>(esphome-latter-core)"] -- "esphome.latter_rpc<br/>(zero-privilege taps & sync)" --> HA["Latter Integration<br/>(ha-latter)"]
    HA -- "latter_push_v1 & latter_set_slots<br/>(17 domains + signed Zero-WAN LAN media)" --> DEV
    BLE["ESPHome BLE Proxies"] -- "RSSI" --> HA
    HA <--> STUDIO["Latter Studio<br/>(live admin panel)"]
    HA <--> ECOSYS["HA Areas · Assist · Music Assistant"]
```

- **Zero-Privilege Bound RPC & Direct Push Sync.** Displays bind strictly by `esphome_device_id` and hardware MAC (`via_device_id`), requiring neither `allow_service_calls` nor `device_slug` YAML substitutions. Outbound taps arrive as atomic `<boot_id>:<seq>|<json>` envelopes over native `esphome.latter_rpc` events (automatically excluded from Home Assistant's SQLite Recorder) into a private `LatterRpcDispatcher`, while inbound state pushes across 17 content-hashed domains (`latter_push_v1` / `latter_set_slots`), keeping signed URLs and preference payloads off Home Assistant's `state_changed` bus and SQLite recorder.
- **Sleep-Safe Preferences, Pi-Friendly Overhead & `O(1)` Area Index.** All 91 typed device preferences persist in config subentries and reconcile offline NVS edits on `device_hello`, so Studio and Device Groups work while battery handhelds hibernate. Designed to run smoothly on a Raspberry Pi 4 / HA Green: local push (`iot_class: local_push`), zero 1 Hz background timers (`sensor.<slug>_timer_ends` uses `TIMESTAMP`), `_unrecorded_attributes` on volatile BLE fields, targeted O(1) Bluetooth matchers, shared 1-ingest camera grid fan-out, and an incremental `AreaStateIndex`.
- **ESP32-Native Signed Local Media Proxy (100% Zero-WAN).** ESP-IDF's JPEG decoder rejects progressive JPEGs and cannot resolve `.local` mDNS hostnames. Latter re-encodes local artwork, `720p` wallpapers, camera snapshots, and live single or 2×2 MJPEG streams as baseline 4:2:0 JPEG on executor threads (applying circular masks for round screens) and serves them strictly over Home Assistant's numeric LAN IPv4 with constant-time, parameter-scoped HMAC signatures (`http/`). Zero outbound cloud or WAN requests are made anywhere in the integration. → [Full-stack System Architecture](docs/architecture.md)

---

## Already Running ESPHome or Building Your Own?

- **Use existing Bluetooth proxies & phones for presence:** Track phones, watches, and local beacons without flashing Latter display firmware. → [Existing ESPHome devices](docs/existing-esphome.md) · [Presence & Bermuda comparison](docs/presence.md#coming-from-bermuda)
- **Automate or port new hardware:** Everything the five flagship displays use is open and documented:

| Reference | Covers |
| :--- | :--- |
| **[Services](docs/reference/services.md)** | All 7 public `latter.*` actions, parameters, security PIN rules, and special targets (`all`, `occupied_areas`, `person.<id>`) |
| **[Entities](docs/reference/entities.md)** | The 3-tier entity architecture across all 8 Home Assistant platforms, occupancy attributes, and `latter_event` payloads |
| **[HTTP API](docs/reference/http-api.md)** | Signed baseline-JPEG & PCM/FLAC endpoints, Bearer wallpaper upload, and Studio WebSocket architecture |
| **[Device protocol](https://github.com/slampton/esphome-latter-core/blob/main/docs/device-protocol.md)** | Discovery, Hardware Manifest v1, 17-domain push sync, and native `esphome.latter_rpc` framing |
| **[Porting hardware](https://github.com/slampton/esphome-latter-core/blob/main/docs/porting-hardware.md)** | Bringing up a new ESP32-S3 or ESP32-P4 display board on `esphome-latter-core` (`latter_core:` schema & `check_boards.py --check-docs`) |

---

## Requirements & Project Status

| Requirement | Version | Notes |
| :--- | :--- | :--- |
| **Home Assistant** | `2026.12.4` or newer | Built-in **Settings → Marketplace** |
| **ESPHome** | `2026.12.3` or newer | Only needed when compiling firmware in ESPHome Device Builder |
| **Music Assistant** | `2.11.3` or newer *(optional)* | Needed for library browsing, queue transfer, and default intercom speakers |
| **Bluetooth proxies** | 1 per Area *(optional)* | ESPHome active proxies verified; assign each proxy to its Home Assistant Area |
| **`ffmpeg`** | Optional (bundled in HA OS) | Used for noise-reduced doorbell camera audio & video streaming |

**Version `0.9.0` (Pre-1.0 Public Beta):**
Latter is feature-complete and bench-validated by the maintainer across all five supported boards, and is now opening up for broader community testing, bug reports, and feedback on the road to `1.0.0`.

- **Tested on hardware (Pre-1.0 Beta):** Auto-discovery, Latter Studio, live zero-reflash sync, Visual Tile-Grid `Pinned` editor & Single-App Mode, Area control, Home Hub, unified two-way Device/Area intercom & live doorbell audio (`CallHub` + `DoorbellBridge`, P4 on-device AEC & S3 Tap-to-Talk), Time/Alarms/Calendar, Music Assistant browsing & transfer, Remote control & voice dictation, BLE Area presence & sensor fusion, doorbell camera popups, and JSON backup/restore.
- **Known Limits:** BLE presence resolves discrete Areas and Floors (including proxy-less Areas via signatures) rather than `(x, y, z)` floorplan coordinates; ESP32-S3 handhelds default to Tap-to-Talk with `-24 dB` software auto-ducking during two-way calls while ESP32-P4 panels run full-duplex on-device AEC.
- **CI Gate:** Every promotion from `dev` to `main` passes `hassfest`, Marketplace validation, `ruff`, `mypy --strict`, `pytest` (95%+ coverage floor against real Home Assistant Core), and the stock `esbuild` + `lit` Studio build with Playwright / axe-core E2E suites (see [CONTRIBUTING.md](CONTRIBUTING.md)).

Feedback, bug reports, and ideas are very welcome: [GitHub Issues](https://github.com/slampton/ha-latter/issues).

---

## Documentation & Removal

| Guide | Covers |
| :--- | :--- |
| **[Getting started](docs/getting-started.md)** | Unboxing to working in ~20 minutes (or 0-display BLE setup in 5 minutes) |
| **[System architecture](docs/architecture.md)** | End-to-end 4-layer design across Studio, `ha-latter`, shared contracts, dual-channel wire, and C++20 firmware |
| **[Latter Studio](docs/studio.md)** | Every System and Device view in the Studio sidebar panel |
| **[Presence](docs/presence.md)** | BLE Area tracking, live calibration, sensor fusion, and migrating from Bermuda |
| **[Existing ESPHome devices](docs/existing-esphome.md)** | Using your Bluetooth proxies, beacons, and phones |
| **[Automations](docs/automations.md)** | Copy-paste YAML recipes for notifications, intercom, presence, and alarms |
| **[Troubleshooting](docs/troubleshooting.md)** | Common setup, image, presence, music, and update fixes |
| **[Reference](docs/reference/)** | Services, entities, and HTTP API specs |

**Removal:** Delete the **Latter** integration entry under **Settings → Devices & Services**, remove **Latter** in **Settings → Marketplace**, and restart Home Assistant. Optional cleanup on disk: `.storage/latter.site`, `.storage/latter.runtime.*`, and `.storage/latter/wallpapers/`.

## Support & License

Latter is free and open source ([Apache License 2.0](LICENSE)), designed, tested on physical hardware, and maintained by Sean Lampton (AI coding assistants are used for drafting code and docs; architecture, hardware bring-up, and bench validation are done by hand). Hardware bring-up costs real money—if Latter is useful to you:
- [GitHub Sponsors](https://github.com/sponsors/slampton) · [Buy Me a Coffee](https://www.buymeacoffee.com/slampton)

[ws-p4-desk]: https://www.waveshare.com/esp32-p4-wifi6-touch-lcd-4b.htm?&aff_id=140049
[ws-p4-35]: https://www.waveshare.com/esp32-p4-wifi6-touch-lcd-3.5.htm?&aff_id=140049
[ws-216]: https://www.waveshare.com/esp32-s3-touch-amoled-2.16.htm?&aff_id=140049
[ws-175c]: https://www.waveshare.com/esp32-s3-touch-amoled-1.75c.htm?&aff_id=140049
[ws-206]: https://www.waveshare.com/esp32-s3-touch-amoled-2.06.htm?&aff_id=140049
