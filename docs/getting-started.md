# Getting Started

This guide takes one Device from the box to fully working in about 20 minutes—or sets up a standalone BLE Area presence hub in under 5 minutes with zero displays.

## What You Need

- **A supported Device** *(optional if setting up standalone BLE presence).* See the [device table](../README.md#get-started-in-minutes).
- **Home Assistant `2026.12.4` or newer** (includes the built-in **Settings → Marketplace**).
- **A desktop browser with Web Serial support** (such as Chrome, Edge, Brave, or Opera), plus a **USB-C data cable** (power-only cables won't expose a serial port).
- **2.4 GHz Wi-Fi.** Neither the ESP32-S3 nor the ESP32-C6 co-processor on the P4 boards joins 5 GHz networks.
- **Optional:** [Music Assistant](https://music-assistant.io) for library browsing and queue transfer, and one ESPHome Bluetooth proxy per Area for roaming presence.

> **Standalone BLE presence (no display yet)?** Skip Steps 1–2, install Latter in Step 3, then go to **Settings → Devices & Services → Add Integration → Latter** and leave **Initial ESPHome Device (optional)** blank. Click **Configure** to open **Latter Studio**, where you can adopt phones/tags under **Devices → Discovered** and tune **System → Areas & presence**. → [Existing ESPHome devices](existing-esphome.md)

---

## 1. Flash the Firmware

Open the **[Latter Web Installer](https://slampton.github.io/esphome-latter-core/)**, pick your Device, click **Connect & Install**, and select the USB serial port. Right after flashing, enter your Wi-Fi credentials in the browser dialog (Improv Serial over USB).

Prefer compiling locally? See the [Flashing guide](https://github.com/slampton/esphome-latter-core/blob/main/docs/flashing.md) for the turnkey ESPHome Device Builder YAML (`api: encryption:` + Noise-encrypted `ota:`).

## 2. Add It to Home Assistant Through ESPHome

Once on Wi-Fi, Home Assistant shows **Discovered: ESPHome**. Web Installer firmware automatically appends a 6-character MAC suffix (`<name>-<mac6>`) so multiple identical Devices can be added side-by-side without mDNS or entity-name collisions. Click **Add**, and assign the Device to the Area where it lives (or usually docks). If you want a custom name, rename the **Device** itself (pencil icon on the ESPHome device page) rather than only the integration entry title.

On first pairing of a Web Installer Device, Home Assistant provisions a unique Noise encryption key and resets the initial connection (~5 seconds). If Home Assistant's **Voice satellite setup** popup briefly shows *"Restarting voice assistant"* and errors out during that handoff, close the popup—the Device is already online and encrypted, and you can finish setting its Area and name on the ESPHome device page.

> **Leave extra permissions off:** Latter communicates over bound Zero-Privilege `esphome.latter_rpc` events and `esphome.<node>_latter_push_v1`. Leave *"Allow the device to perform Home Assistant actions"* **unchecked**.

## 3. Install Latter from the Home Assistant Marketplace

1. Open **Settings → Marketplace → ⋮ → Custom repositories**.
2. Add `https://github.com/slampton/ha-latter` with category **Integration**.
3. Install **Latter**. On Home Assistant `2026.12+`, new Marketplace installs load immediately without requiring a full restart (restart Home Assistant after future updates).

## 4. Set Up the Latter Hub & Adopt Devices

Under **Settings → Devices & Services**, click **Add** on **Discovered: Latter** (or **Add Integration → Latter**):

| Field | What to Choose |
| :--- | :--- |
| **Initial ESPHome Device (optional)** | Pre-selected when discovered—Latter binds to this `esphome_device_id` and hardware MAC (or leave blank to start a 0-display hub). |
| **Device Group** | Defaults to **Auto-detect** from the hardware manifest (*Pocket Carry*, *Handhelds*, *Wearables*, or *Wall & Desk Panels*), or pick a specific Device group. |
| **Track the Area with BLE Proxies** | Pre-checked for handhelds and wearables; automatically unchecked for stationary panels already assigned to an Area in Step 2. |

**Adding a second display, phone, or BLE tag later:** Latter uses a single System hub entry. Whenever you add more Latter displays or Bluetooth trackers, open **Latter Studio → Devices → Discovered** and click **Adopt**—Studio binds the Device in one click and jumps straight to its **Overview** page (you can also click **Ignore** on test nodes, or use **Add Device** / **Add BLE Tag** on the Latter integration page).

## 5. Configure in Latter Studio

Click **Latter** in the Home Assistant sidebar—or click **Configure** on the **Latter** integration card under **Settings → Devices & Services** (admin users only):

1. **System → Shared entities & Photos:** select your weather entity, plus any security alarm, thermostat zones, door locks, garage doors, robot vacuums, cameras, calendars, and custom colors, and upload or import photos in **System → Photos**.
2. **System → Media & remotes:** add TVs, streaming boxes, or AV receivers as remote slots, and map any AV-receiver speaker volumes under **Speaker volume overrides**.
3. **Devices → your Device → Overview:** set its **Device group** and **Assigned person** under **Assignments**, and configure recurring 2-way **Alarms** under **Timers & alarms**.
4. **Devices → your Device → Display & Interface:** choose your **Screensaver**, **Brightness** (including per-Area *Ambient light*), **Colors**, and **Wallpapers** on **Display**, then reorder or toggle apps on the **App Dock** and click **Configure** on **Cameras**, **Time** (to add custom-labeled **World clocks**), **Music**, **Home hub**, or **Area control** on **Interface**.
5. **Devices → your Device → Audio:** pick the Device's **Default music speaker** (under **Music playback**) and Assist wake word.
6. **Devices → your Device → System → Perimeter security** *(optional)*: set the policy (`Auto`, `Allow`, `Require PIN`, or `Block`) and PIN for locks, garage covers, and code-less alarms (Home Assistant alarm panels with their own code prompt automatically).

Every change reaches online Devices within a second or two—nothing needs to be reflashed, and edits made while a battery Device is sleeping queue automatically in Home Assistant until it wakes.

![Latter Studio — Device Overview](media/studio-device-overview.png)

## 6. Try It Out

- **Swipe up** from the bottom edge to return Home from any app.
- Tap the **clock** on Home to open the 4-tab **Time** app, or tap **Area** to control lights, climate, and shades in the Device's current Area.
- Open **Music** to pick a speaker and browse your Music Assistant library.
- Say **"Okay Nabu"** while USB-docked (default on battery boards; change anytime in **Studio → Devices → Audio** or via `select.<slug>_wake_word_mode`).

## 7. Optional: Calibrate BLE Area Presence

With **Track the Area with BLE Proxies** enabled and one Area-assigned ESPHome Bluetooth proxy per Area, Latter provisions a unique per-Device 128-bit BLE UUID derived from your System's private CSPRNG secret and enables the Device's beacon automatically (`device_prefs.ble_beacon_enabled`). Open **System → Areas & presence** in Studio, keep **Live stream on** active, walk between Areas, and click **Calibrate Area** anywhere a neighboring proxy wins or in proxy-less interior Areas. → [Presence guide](presence.md)

---

## Performance & System Requirements

`ha-latter` is local-push (`iot_class: local_push`) with zero polling loops, zero 1 Hz background timers (`sensor.<slug>_timer_ends` uses `TIMESTAMP`), targeted O(1) Bluetooth matchers (unrelated neighborhood BLE traffic never enters Python), `_unrecorded_attributes` on volatile presence fields, 45 s debounced `.storage` writes, bounded image/camera concurrency, and a code-split ~116 KB initial Brotli Latter Studio UI with resource-scoped WebSocket updates.

| Tier | Target Hardware | Recommended Scale | Camera Streaming Guidance |
| :--- | :--- | :--- | :--- |
| **Minimum** | **Home Assistant Green / Raspberry Pi 4** (2–4 GB RAM, quad-core ARM, eMMC/SD) | **1–8 Devices** (+ BLE tags, full BLE presence, audio/Sendspin, Studio) | **1–2 simultaneous camera views** (or 1 shared grid) using camera **sub-streams** (480p–720p, 2–5 fps) |
| **Recommended** | **Raspberry Pi 5 / Intel N100 / Mini PC / VM** (4+ GB RAM, SSD) | **15+ Devices**, multi-tab Studio, large photo libraries, dense BLE proxy meshes | **Multiple concurrent camera streams & grids** without contention |

---

## Quick Checks If Needed

- **"Discovered: Latter" never appears:** confirm the device is online in the ESPHome integration (Latter rescans 5 seconds after device-registry updates, or reload ESPHome to trigger a scan). If the Latter hub is already set up, look under **Studio → Devices → Discovered** (and check any collapsed **Ignored** list).
- **Screens stay empty or taps do nothing:** confirm the bound ESPHome device is online and connected to Home Assistant, and both `esphome-latter-core` and `ha-latter` are on lockstep `v0.9.0+` builds (`esphome.<node>_latter_push_v1` and `esphome.<node>_latter_set_slots` appear in **Developer Tools → Actions**). → [Troubleshooting](troubleshooting.md)
- **Recorder & SD-card hygiene out of the box:** Latter automatically excludes its `esphome.latter_rpc` wire events from Home Assistant's SQLite Recorder (`Recorder.exclude_event_types`), marks volatile BLE RF attributes unrecorded, and keeps all typed device preferences off `home-assistant_v2.db` — zero manual `configuration.yaml` exclusions needed.
- **Replacing physical hardware:** if you swap in a new ESP32 board for an existing Device, open **Settings → Devices & Services → Latter**, click **⋮ → Reconfigure** (**Reconfigure or Replace Hardware**) on that Device subentry, and pick the replacement ESPHome device to rebind it in place while keeping all Studio shortcuts, settings, and Area rules.
