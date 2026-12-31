# HTTP API Reference

Latter registers **8 local-only `HomeAssistantView` endpoints** under `/api/latter/` ([`http/`](../../custom_components/latter/http/), [`cameras/`](../../custom_components/latter/cameras/), [`intercom/`](../../custom_components/latter/intercom/), [`wallpapers/`](../../custom_components/latter/wallpapers/)).

Device media, MJPEG stream, and audio endpoints allow an ESP32 on the local LAN to fetch baseline JPEGs, live MJPEG frames, and camera audio streams without carrying a long-lived Home Assistant bearer token; Studio multipart photo uploads use Home Assistant's authenticated administrator session. Every endpoint operates **100% locally on your LAN (Zero-WAN)** with private/loopback/link-local client IP enforcement.

---

## URL Signing & LAN Resolution

Latter stores a 256-bit HMAC root secret in `.storage/latter.site` (rotatable anytime via **Rotate signing key** in Studio) and derives purpose-separated subkeys via RFC 5869 HKDF-SHA256 (`"assets"` for artwork & wallpapers; `"privacy"` bound to `privacy_subkey_epoch` for cameras & audio). Unauthenticated `GET` resource URLs carry `sig=<expiry>.<128-bit HMAC-SHA256>`, binding the target scope (`<subentry_id>` or `system` for Studio previews), resource type, server-chosen dimensions/crop/allowlist hash, and expiry timestamp, verified in constant time (with active camera streams revoked immediately on secret rotation, allowlist removal, or device cleanup, and capped at `2` subscribers per Device / `16` System-wide):

| Endpoint / Resource | Auth / Expiry Mode | Lifetime | Signed Canonical Resource / Check |
| :--- | :--- | :--- | :--- |
| **Artwork** | Day-bucketed HMAC | 48 h (2–3 days to UTC midnight) | `artwork\|<w>\|<h>\|<shape>` |
| **Wallpaper / Photo frame** (device & Studio preview) | Day-bucketed HMAC | 48 h (2–3 days to UTC midnight) | `wallpaper:<src>\|<w>\|<h>\|<shape>\|<mode>` |
| **Camera snapshot** (device & Studio preview) | Day-bucketed / `600 s` Studio HMAC | 48 h device / 10 min Studio | `camera:<entity_id>\|<w>\|<h>\|<shape>` or `camera_allow:<allowlist_hash>\|<w>\|<h>\|<shape>` |
| **Camera live MJPEG stream** (single) | Day-bucketed HMAC | 48 h | `camera_stream:<allowlist_hash>\|<max_w>\|<max_h>\|<max_fps>` |
| **Camera live MJPEG grid** (2×2 & `single_frame=1`) | Day-bucketed HMAC | 48 h | `camera_stream:<allowlist_hash>\|<max_w>\|<max_h>\|<max_fps>` |
| **Intercom / doorbell two-way WebSocket** | Exact-expiry HMAC (`"privacy"` subkey) | 10 minutes | `intercom_ws:<call_id>` |
| **Doorbell live TX WAV stream** | Exact-expiry HMAC (`"privacy"` subkey) | 10 minutes | `intercom_tx:<call_id>` |
| **Studio photo upload** | HA Admin `Bearer` | Current admin session | `requires_auth = True` + `hass_user.is_admin` |

Day-bucketed signatures stay identical throughout a UTC day so Protocol v1 content hashes remain stable and devices avoid redundant image downloads. LAN IPv4 addresses are resolved asynchronously via `homeassistant.components.network.async_get_source_ip` (zero blocking sockets on the event loop) so ESP32 clients never hit `.local` mDNS names.

---

## Local Baseline JPEG & MJPEG Transcoding

Every image endpoint decodes and re-encodes on an executor thread (or shared `CameraStreamHub`) as a **baseline (non-progressive) 4:2:0 JPEG** sized to the panel's dimensions (`<= 480×480` for artwork, `<= 1280×1280` for wallpapers, `<= 768×768` for P4 cameras / `<= 512×512` on S3, `16 px`-aligned on ESP32-P4 hardware JPEG decode), applying a circular mask over black when `shape=circle`:

| Source | Resampling | JPEG Quality | Notes |
| :--- | :--- | :--- | :--- |
| **Artwork & Wallpapers** | Lanczos | `85`, optimized | Artwork fetches strictly through Home Assistant's native `media_player.async_get_media_image` / local `entity_picture` (`<= 8 MB`, zero outbound WAN redirects); wallpapers dim to 78% brightness for text contrast; cached responses emit strong `ETag` headers and return `304 Not Modified` on `If-None-Match` |
| **Camera Snapshot & Live MJPEG** | Bilinear / `ffmpeg` | `72` (`> 300k` px) / `80` | Backed by `CameraStreamHub` shared single-ingest fan-out (`multipart/x-mixed-replace` MJPEG with `Content-Length` framing and `Cache-Control: private, no-store`) |

---

## Endpoints

### 1. `GET /api/latter/artwork/{target_device}`
Serves active speaker album art locally via Home Assistant's `media_player` image interface (retaining the last valid frame across transient track-change gaps).
- **Query params:** `sig` (**required**), optional `m` / `v` cache buster, `w`, `h`, `shape`.

### 2. `GET /api/latter/wallpaper/{target_device}`
Serves a wallpaper or *Photo frame* screensaver image for a Device subentry (strictly private/LAN client IPs) or `"system"` Studio preview.
- **Query params:** `sig` (**required**), `src` (`preset:<name>` across the **6 bundled `720p` presets**—`forest_mountains`, `wheat_field`, `ocean_waves`, `sahara_dunes`, `andromeda_galaxy`, `mars_crater`—or `photo:<id>` from `.storage/latter/wallpapers/`), optional `w`, `h`, `shape`, `mode` (`wallpaper` \| `screensaver` \| `preview`).

### 3. `POST /api/latter/wallpaper/upload`
Accepts a `multipart/form-data` photo upload up to **15 MB** from Latter Studio (`XMLHttpRequest` with `Authorization: Bearer <token>`), validates image dimensions, stores the master photo + normalized `(crop_x, crop_y, crop_zoom)` metadata and collection membership in `.storage/latter/wallpapers/` without hitting Home Assistant's 4 MB WebSocket frame limit, and returns the updated photo catalog.

### 4. `GET /api/latter/camera/{target_device}`
Serves a baseline-JPEG snapshot from a configured camera (or a `600 s` signed Studio preview on `target_device="system"`).
- **Query params:** `sig` (**required**, binding `entity_id`, `w`, `h`, `shape`), `entity_id`, `w`, `h`, `shape`, optional `rot` (`0` \| `90` \| `180` \| `270`).

### 5. `GET /api/latter/camera_stream/{target_device}`
Streams live baseline-JPEG frames (`multipart/x-mixed-replace`) for a single configured camera via `CameraStreamHub`.
- **Query params:** `sig` (**required**), `entity_id`, `w`, `h`, `fit` (`contain` \| `fill`), `fps`, optional `rot` (`0` \| `90` \| `180` \| `270`).

### 6. `GET /api/latter/camera_grid/{target_device}`
Streams a server-composited `2×2` baseline-JPEG quad view (`multipart/x-mixed-replace`) across up to 4 configured cameras for the on-device **Cameras → Grid** tab, or returns a single composited `image/jpeg` when `single_frame=1` is passed (used in `Snapshots` mode).
- **Query params:** `sig` (**required**, binding the Device's `camera_stream:` allowlist hash and video caps), `cameras` (comma-separated `camera.*` entities, validated against the allowlist), `w`, `h`, `fps`, `fit` (`contain` \| `fill`), optional `single_frame` (`1` \| `true`).

### 7. `GET /api/latter/intercom/ws/{target_device}`
Full-duplex binary PCM16 WebSocket endpoint (`16 kHz` mono, `20 ms` = `640 B` PCM + `8 B` header = `648 B`/frame) managed per-Site by `CallHub` (`intercom/call_hub.py`, at most `4` concurrent calls, `30 s` ring timeout, `300 s` max call duration, zero Python DSP on Device-to-Device calls, bounded drop-oldest frame queues). Serves both Device ↔ Device / Area hunt-group Intercom and live 2-way / listen-only Doorbell calls.
- **Query params:** `call_id` (**required**), `sig` (**required**, binding `intercom_ws:<call_id>` under the Device's `"privacy"` HKDF subkey).

### 8. `GET /api/latter/intercom/tx/{call_id}`
Serves an unbounded streaming `16 kHz` mono PCM16 RIFF/WAVE (`audio/wav`) uplink feed from an active `DoorbellBridge` (`intercom/doorbell_bridge.py`) to either Home Assistant's `go2rtc` RTSP/ONVIF backchannel or a doorbell `media_player` talkback speaker (with automatic silence keepalive when muted/idle and single-consumer generation superseding). Returns uniform `403 Forbidden` when `call_id` is inactive or `sig` is invalid to prevent LAN call-ID enumeration.
- **Query params:** `sig` (**required**, binding `intercom_tx:<call_id>` under the calling Device's `"privacy"` HKDF subkey).

### Studio Static Mount
Latter Studio serves its content-hashed admin `panel_custom` bundle (`latter-studio.js`, code-split lazy `latter-studio-chunk-*.js` view/dialog/island chunks, lazy `latter-studio-mdi.js`, and deterministic precompressed `.gz`/`.br` siblings) from a versioned static mount (`/latter_ui_<ver>`). Aside from `POST /api/latter/wallpaper/upload`, Studio communicates exclusively over admin-gated WebSocket commands (`latter/system/*` and `latter/device/*`, version-locked via `STUDIO_REV` in `const.py` / `studio_contract.json`). Integration brand icons live in `custom_components/latter/brand/` and are served natively by Home Assistant.
