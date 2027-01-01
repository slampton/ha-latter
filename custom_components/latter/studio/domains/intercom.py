"""Studio `intercom` domain: doorbell speaker test, announcements, and signed camera preview URLs."""

from __future__ import annotations

from typing import Any, Final
from urllib.parse import quote

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import probatio as vol

from ...const import DOMAIN
from ...coordinator import LatterCoordinator
from ...doorbell import (
    async_schedule_door_speaker_restore,
    async_speak_to_doorbell_speaker,
    resolve_doorbell_targets,
)
from ...hub_registry import get_latter_system, iter_coordinators
from ...protocol_specs import STUDIO_LIMITS
from ..schema_helpers import (
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..settings_cleaners import (
    MAX_ANNOUNCE_MESSAGE_LEN,
    MAX_ANNOUNCE_TITLE_LEN,
    clean_announcement,
    clean_entity_id,
    system_settings_view,
)
from ..state_gates import DEFAULT_STUDIO_ACTOR, ActorContext
from .common import CommandHandler, StudioCommandError, payload_device

_ENTITY_ID_MAX_LEN: Final = int(STUDIO_LIMITS["entity_id_max_len"])
_DOORBELL_TEST_REPLY_MAX_LEN: Final = int(STUDIO_LIMITS["doorbell_test_reply_max_len"])
_CAMERA_PREVIEW_TTL_S: Final = 600


async def _cmd_test_doorbell_speaker(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    speaker_coord = payload_device(hass, body, "the Device to test from")
    cameras = system_settings_view(global_cfg)["camera_entities"]
    cam_ent = str(body.get("camera_entity") or "").strip()
    if not cameras:
        raise StudioCommandError(
            "invalid_format", "Add a camera in Shared entities first"
        )
    if cam_ent not in cameras:
        raise StudioCommandError(
            "not_allowed", f"'{cam_ent}' isn't one of the System cameras"
        )
    msg = str(body.get("message") or "").strip()
    if not msg:
        raise StudioCommandError("invalid_format", "message is required")
    target_info = resolve_doorbell_targets(
        hass, cam_ent, speaker_coord.prefs.volume_overrides
    )
    door_spk = str(target_info.get("door_speaker") or "").strip()
    if not door_spk:
        raise StudioCommandError(
            "not_supported",
            f"No door speaker is linked to '{cam_ent}'",
        )
    try:
        prev_vol = await async_speak_to_doorbell_speaker(
            hass,
            door_spk,
            msg,
            tts_lead_in=bool(target_info.get("tts_lead_in")),
            reraise=True,
        )
    except (HomeAssistantError, ServiceValidationError) as err:
        raise StudioCommandError("command_failed", str(err)) from err
    async_schedule_door_speaker_restore(hass, speaker_coord, door_spk, msg, prev_vol)


async def _cmd_send_announcement(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    announcement = clean_announcement(
        body, {c.device_slug for c in iter_coordinators(hass) if not c.is_ble_tag}
    )
    data = dict(announcement["data"])
    raw_cam = str(body.get("camera_entity") or "").strip()
    if announcement["include_camera"] or raw_cam:
        cameras = system_settings_view(global_cfg)["camera_entities"]
        if not cameras:
            raise StudioCommandError(
                "invalid_format",
                "Add a camera in Shared entities first, or turn off the camera snapshot",
            )
        if raw_cam:
            if raw_cam not in cameras:
                raise StudioCommandError(
                    "not_allowed", f"'{raw_cam}' isn't one of the System cameras"
                )
            data["camera_entity"] = raw_cam
        else:
            data["camera_entity"] = cameras[0]
    try:
        await hass.services.async_call(
            DOMAIN, announcement["service"], data, blocking=True
        )
    except (HomeAssistantError, ServiceValidationError) as err:
        raise StudioCommandError("command_failed", str(err)) from err


async def _cmd_mint_camera_preview_url(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    cam_ent = clean_entity_id(
        body.get("camera_entity"),
        ("camera",),
        strict=False,
        label="camera_entity",
    )
    if not cam_ent:
        raise StudioCommandError(
            "invalid_format", "camera_entity must be a valid camera.* entity ID"
        )
    if hass.states.get(cam_ent) is None:
        raise StudioCommandError("not_found", f"Camera '{cam_ent}' was not found")
    sys_obj = get_latter_system(hass)
    if sys_obj is None:
        raise StudioCommandError("not_ready", "Latter System is not initialized")
    sig = sys_obj.url_signer.sign_on_demand_resource(
        f"camera:{cam_ent}|320|180|square|0|contain",
        ttl_s=_CAMERA_PREVIEW_TTL_S,
    )
    extra["camera_entity"] = cam_ent
    extra["preview_url"] = (
        f"/api/latter/camera/system"
        f"?entity_id={quote(cam_ent, safe='')}&w=320&h=180&shape=square&rot=0&fit=contain&sig={sig}"
    )
    extra["expires_in"] = _CAMERA_PREVIEW_TTL_S


INTERCOM_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "test_doorbell_speaker": _schema({
        vol.Optional("subentry_id"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("camera_entity"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("message"): _str_cap(_DOORBELL_TEST_REPLY_MAX_LEN),
    }),
    "send_announcement": _schema({
        vol.Optional("mode"): _str_cap(32),
        vol.Optional("target_device"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("title"): _str_cap(MAX_ANNOUNCE_TITLE_LEN),
        vol.Optional("message"): _str_cap(MAX_ANNOUNCE_MESSAGE_LEN),
        vol.Optional("priority"): _str_cap(32),
        vol.Optional("include_camera"): bool,
        vol.Optional("camera_entity"): _str_cap(_ENTITY_ID_MAX_LEN),
    }),
    "mint_camera_preview_url": _schema({
        vol.Required("camera_entity"): _str_cap(_ENTITY_ID_MAX_LEN),
    }),
}

INTERCOM_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "test_doorbell_speaker": _cmd_test_doorbell_speaker,
    "send_announcement": _cmd_send_announcement,
    "mint_camera_preview_url": _cmd_mint_camera_preview_url,
}
