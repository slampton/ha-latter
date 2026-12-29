"""Per-Device persisted runtime store and RPC receiver factory registry."""

from __future__ import annotations

from collections.abc import Callable
import json
import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from ..const import STORAGE_KEY_PREFIX, STORAGE_VERSION
from ..hub_registry import peek_domain_data
from ..identity import is_valid_hardware_manifest, normalize_hardware_manifest
from ..protocol_codec import REMOTE_MAX_RECORDS
from ..protocol_specs import STUDIO_LIMITS

if TYPE_CHECKING:
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)

RUNTIME_SAVE_DELAY_SECONDS: Final[float] = 45.0
_MAX_REMOTE_SLOTS: Final[int] = REMOTE_MAX_RECORDS
_MAX_HALF_STEP_ENTITIES: Final[int] = int(
    STUDIO_LIMITS["half_step_volume_entities_max"]
)
_PERSISTED_MATCHED_ADDRESSES: Final[int] = int(
    STUDIO_LIMITS["persisted_matched_ble_addresses_max"]
)

_RPC_RECEIVER_FACTORY: Callable[[HomeAssistant, Any], Any] | None = None


def register_rpc_receiver_factory(
    factory: Callable[[HomeAssistant, Any], Any],
) -> None:
    """Register the `LatterRpcReceiver` constructor from `services.rpc_receiver` (acyclic hook)."""
    global _RPC_RECEIVER_FACTORY
    _RPC_RECEIVER_FACTORY = factory


def get_rpc_receiver_factory() -> Callable[[HomeAssistant, Any], Any] | None:
    """Return the registered `LatterRpcReceiver` factory, if loaded."""
    return _RPC_RECEIVER_FACTORY


class LatterDeviceRuntime:
    """Manages change-gated `.storage/latter.runtime.<entry_id>` persistence and `device_hello` state."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the per-device runtime store."""
        self.hass = hass
        self.entry_id = entry_id
        self.store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.{entry_id}"
        )
        self._last_persisted_snapshot: dict[str, Any] | None = None
        self._dirty: bool = False
        self._closed: bool = False
        self.hello_manifest: dict[str, Any] = {}
        self.last_boot_id: str = ""

    @property
    def is_dirty(self) -> bool:
        """Return True when a delayed runtime snapshot save is pending."""
        return self._dirty

    async def async_load(self) -> dict[str, Any]:
        """Load persisted runtime state from disk."""
        try:
            stored = await self.store.async_load()
            if isinstance(stored, dict):
                return stored
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Failed loading Latter runtime store: %s", err)
        return {}

    @callback
    def schedule_save(self, snapshot_builder: Callable[[], dict[str, Any]]) -> None:
        """Persist runtime state to HA Store only when semantic values change."""
        if self._closed:
            return
        snap = snapshot_builder()
        if snap == self._last_persisted_snapshot:
            return
        self._last_persisted_snapshot = dict(snap)
        self._dirty = True

        @callback
        def _build_for_store() -> dict[str, Any]:
            latest = snapshot_builder()
            self._last_persisted_snapshot = dict(latest)
            self._dirty = False
            return latest

        self.store.async_delay_save(
            _build_for_store, delay=RUNTIME_SAVE_DELAY_SECONDS
        )

    async def async_flush(self, snapshot: dict[str, Any]) -> None:
        """Immediately persist a runtime snapshot to disk and cancel any delayed save."""
        if self._closed:
            return
        self._last_persisted_snapshot = dict(snapshot)
        self._dirty = False
        await self.store.async_save(snapshot)

    async def async_flush_if_dirty(self, snapshot: dict[str, Any]) -> None:
        """Flush immediately only when a delayed runtime save is pending."""
        if self._dirty and not self._closed:
            await self.async_flush(snapshot)

    @callback
    def close(self) -> None:
        """Stop future saves and cancel any pending delayed/final-write store callbacks."""
        self._closed = True
        self._dirty = False
        # HA Core's Store exposes make_read_only() (stops disk writes) but lacks a public
        # cancel_delay_save() hook, so cancel pending delay/final-write listeners defensively
        # on dynamic subentry teardown to avoid dangling timer handles.
        for attr in (
            "_async_cleanup_delay_listener",
            "_async_cleanup_final_write_listener",
        ):
            cancel_fn = getattr(self.store, attr, None)
            if callable(cancel_fn):
                cancel_fn()
        self.store.make_read_only()

    async def async_remove(self) -> None:
        """Close the runtime store and delete `.storage/latter.runtime.<entry_id>` from disk."""
        self.close()
        await self.store.async_remove()

    def seed_snapshot(self, snapshot: dict[str, Any]) -> None:
        """Record the baseline snapshot after initial load."""
        self._last_persisted_snapshot = dict(snapshot)
        self._dirty = False

    def apply_device_hello(
        self, boot_id: str, manifest_raw: str
    ) -> tuple[bool, dict[str, Any] | None]:
        """Parse `device_hello` handshake and return `(is_new_boot, parsed_manifest_or_none)`."""
        parsed_manifest: dict[str, Any] | None = None
        if manifest_raw and manifest_raw.strip().startswith("{"):
            try:
                parsed = json.loads(manifest_raw)
                if is_valid_hardware_manifest(parsed):
                    self.hello_manifest = dict(parsed)
                    parsed_manifest = self.hello_manifest
            except (ValueError, TypeError):
                pass

        clean_boot_id = str(boot_id or "").strip()
        is_new_boot = bool(clean_boot_id and clean_boot_id != self.last_boot_id)
        if clean_boot_id:
            self.last_boot_id = clean_boot_id
        return is_new_boot, parsed_manifest


def build_persisted_snapshot(
    coord: LatterCoordinator,
    *,
    runtime: LatterDeviceRuntime,
    persisted_media_position: float,
    entered_hibernate: bool,
    matched_ble_addresses: list[str],
) -> dict[str, Any]:
    """Serialize `coord`'s semantic runtime state for `.storage/latter.runtime.<subentry_id>`."""
    domain_data = peek_domain_data(coord.hass)
    half_step_ents = (
        sorted(domain_data.half_step_volume_entities)[:_MAX_HALF_STEP_ENTITIES]
        if domain_data is not None and domain_data.half_step_volume_entities
        else []
    )
    return {
        "esphome_device_id": str(coord.esphome_device_id or ""),
        "alert_id": coord.alert_id,
        "active_speaker": coord.active_speaker,
        "last_speaker": coord.last_speaker,
        "active_area_id": coord.active_area_id or "",
        "active_remote_slot": coord.active_remote_slot,
        "remote_session_active": coord.remote_session_active,
        "remote_session_area_id": coord.remote_session_area_id,
        "current_wallpaper": coord.current_wallpaper,
        "current_screensaver_photo": coord.current_screensaver_photo,
        "last_media_uri": coord.last_media_uri,
        "last_media_type": coord.last_media_type,
        "last_media_title": coord.last_media_title,
        "last_media_artist": coord.last_media_artist,
        "last_media_album": coord.last_media_album,
        "last_media_duration": round(coord.last_media_duration, 1),
        "last_media_position": round(persisted_media_position, 1),
        "last_device_health": coord.last_device_health,
        "hello_manifest": runtime.hello_manifest,
        "last_boot_id": runtime.last_boot_id,
        "entered_hibernate": entered_hibernate,
        "matched_ble_addresses": list(matched_ble_addresses[:_PERSISTED_MATCHED_ADDRESSES]),
        "half_step_volume_entities": half_step_ents,
        "prefs_seq": coord.prefs_seq,
        "prefs_key_seq": dict(coord.prefs_key_seq),
        "device_config_rev": coord.device_config_rev,
        "pin_lockout": coord.pin_lockout.export_state(),
    }


def _apply_stored_media_and_visuals(
    coord: LatterCoordinator,
    stored: dict[str, Any],
    *,
    set_persisted_media_position: Callable[[float], None],
) -> None:
    if saved_spk := str(stored.get("active_speaker") or "").strip():
        coord.apply_active_speaker_change(
            saved_spk,
            update_last_speaker=False,
            clear_transfer_hold=False,
            reset_lyrics=False,
            persist=False,
        )
    if saved_last := str(stored.get("last_speaker") or "").strip():
        coord.last_speaker = saved_last
    if (saved_area := str(stored.get("active_area_id") or "").strip()) and not coord.active_area_id:
        coord.active_area_id = saved_area
    saved_slot = stored.get("active_remote_slot")
    if isinstance(saved_slot, int) and 1 <= saved_slot <= _MAX_REMOTE_SLOTS:
        coord.active_remote_slot = saved_slot
    if saved_wp := str(stored.get("current_wallpaper") or "").strip():
        coord.current_wallpaper = saved_wp
    if saved_ss := str(stored.get("current_screensaver_photo") or "").strip():
        coord.current_screensaver_photo = saved_ss
    coord.last_media_uri = str(stored.get("last_media_uri") or "")
    coord.last_media_type = str(stored.get("last_media_type") or "music")
    coord.last_media_title = str(stored.get("last_media_title") or "")
    coord.last_media_artist = str(stored.get("last_media_artist") or "")
    coord.last_media_album = str(stored.get("last_media_album") or "")
    coord.last_media_duration = float(stored.get("last_media_duration") or 0.0)
    coord.last_media_position = float(stored.get("last_media_position") or 0.0)
    set_persisted_media_position(coord.last_media_position)


def apply_stored_runtime(
    coord: LatterCoordinator,
    stored: dict[str, Any],
    *,
    runtime: LatterDeviceRuntime,
    set_persisted_media_position: Callable[[float], None],
    set_entered_hibernate: Callable[[bool], None],
    set_matched_ble_addresses: Callable[[list[str]], None],
) -> None:
    """Restore persisted runtime state into `coord` and `runtime` on startup."""
    if not stored:
        return
    coord.alert_id = max(0, int(stored.get("alert_id") or 0))
    _apply_stored_media_and_visuals(
        coord,
        stored,
        set_persisted_media_position=set_persisted_media_position,
    )
    saved_esp_id = str(stored.get("esphome_device_id") or "").strip()
    cur_esp_id = str(coord.esphome_device_id or "").strip()
    hardware_replaced = bool(saved_esp_id and cur_esp_id and saved_esp_id != cur_esp_id)
    if not hardware_replaced:
        saved_health = stored.get("last_device_health")
        coord.last_device_health = (
            saved_health if isinstance(saved_health, dict) else None
        )
        saved_manifest = normalize_hardware_manifest(stored.get("hello_manifest"))
        if saved_manifest:
            runtime.hello_manifest = saved_manifest
        if saved_boot_id := str(stored.get("last_boot_id") or "").strip():
            runtime.last_boot_id = saved_boot_id
        set_entered_hibernate(bool(stored.get("entered_hibernate")))
        coord.restore_remote_session_state(
            bool(stored.get("remote_session_active")),
            str(stored.get("remote_session_area_id") or "").strip(),
        )
        raw_matched = stored.get("matched_ble_addresses")
        if isinstance(raw_matched, list):
            set_matched_ble_addresses(
                [
                    norm
                    for item in raw_matched[:_PERSISTED_MATCHED_ADDRESSES]
                    if (norm := str(item or "").strip().upper())
                ]
            )
    raw_half_step = stored.get("half_step_volume_entities")
    if (
        isinstance(raw_half_step, list)
        and (domain_data := peek_domain_data(coord.hass)) is not None
    ):
        for ent in raw_half_step[:_MAX_HALF_STEP_ENTITIES]:
            clean_ent = str(ent or "").strip()
            if (
                clean_ent
                and "." in clean_ent
                and len(domain_data.half_step_volume_entities) < _MAX_HALF_STEP_ENTITIES
            ):
                domain_data.half_step_volume_entities.add(clean_ent)
    coord.prefs_seq = max(0, int(stored.get("prefs_seq") or 0))
    coord.device_config_rev = max(1, int(stored.get("device_config_rev") or 1))
    raw_key_seq = stored.get("prefs_key_seq")
    if isinstance(raw_key_seq, dict):
        coord.prefs_key_seq = {
            str(k): max(0, int(v))
            for k, v in raw_key_seq.items()
            if isinstance(v, (int, float))
        }
    coord.pin_lockout.load_state(stored.get("pin_lockout"))
