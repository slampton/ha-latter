"""Persistent bounded ring store for Latter security and admin audit events."""

from __future__ import annotations

from collections import deque
import logging
from typing import Any, Final, TypedDict

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DEFAULT_SITE_ID
from .site_runtime import (
    get_site_runtime,
    iter_site_runtimes,
    normalize_site_id,
    peek_site_runtime,
)

_LOGGER = logging.getLogger(__name__)

AUDIT_STORAGE_VERSION: Final = 1
AUDIT_STORAGE_KEY_PREFIX: Final = "latter.audit_log"
MAX_AUDIT_ENTRIES: Final = 200
_AUDIT_SAVE_DELAY_S: Final = 5.0
_MAX_MESSAGE_LEN: Final = 240


class AuditEntryDict(TypedDict):
    """Structured persistent security/admin audit record."""

    ts: str
    level: str
    category: str
    action: str
    actor_user_id: str
    actor_role: str
    actor_origin: str
    site_id: str
    target: str
    outcome: str
    message: str


def audit_storage_key_for_site(site_id: str) -> str:
    """Return the Home Assistant storage key for `site_id`'s audit log."""
    norm = normalize_site_id(site_id)
    return (
        AUDIT_STORAGE_KEY_PREFIX
        if norm == DEFAULT_SITE_ID
        else f"{AUDIT_STORAGE_KEY_PREFIX}.{norm}"
    )


def _normalize_entry(raw: Any, default_site_id: str) -> AuditEntryDict | None:
    if not isinstance(raw, dict):
        return None
    action = str(raw.get("action") or "").strip()[:64]
    if not action:
        return None
    return {
        "ts": str(raw.get("ts") or "")[:40],
        "level": str(raw.get("level") or "INFO").upper()[:12],
        "category": str(raw.get("category") or "admin").strip()[:32],
        "action": action,
        "actor_user_id": str(raw.get("actor_user_id") or "")[:64],
        "actor_role": str(raw.get("actor_role") or "admin")[:16],
        "actor_origin": str(raw.get("actor_origin") or "studio")[:16],
        "site_id": normalize_site_id(str(raw.get("site_id") or default_site_id)),
        "target": str(raw.get("target") or "")[:64],
        "outcome": str(raw.get("outcome") or "ok")[:32],
        "message": str(raw.get("message") or "")[:_MAX_MESSAGE_LEN],
    }


class SecurityAuditStore:
    """Bounded persistent ring buffer for security and administrative audit entries."""

    def __init__(
        self,
        hass: HomeAssistant,
        site_id: str = DEFAULT_SITE_ID,
        *,
        max_entries: int = MAX_AUDIT_ENTRIES,
    ) -> None:
        """Initialize the site-scoped persistent security audit store."""
        self.hass = hass
        self.site_id = normalize_site_id(site_id)
        self._max_entries = max(1, int(max_entries))
        self._entries: deque[AuditEntryDict] = deque(maxlen=self._max_entries)
        self._store: Store[dict[str, Any]] = Store(
            hass, AUDIT_STORAGE_VERSION, audit_storage_key_for_site(self.site_id)
        )
        self._dirty: bool = False
        self._closed: bool = False
        self._loaded: bool = False

    @property
    def is_dirty(self) -> bool:
        """Return True when unpersisted audit records are buffered."""
        return self._dirty

    @property
    def loaded(self) -> bool:
        """Return True after initial disk hydration has completed."""
        return self._loaded

    def _serialize(self) -> dict[str, Any]:
        return {
            "version": AUDIT_STORAGE_VERSION,
            "site_id": self.site_id,
            "entries": list(self._entries),
        }

    async def async_load(self) -> None:
        """Hydrate persisted audit records from HA storage."""
        self._closed = False
        try:
            raw = await self._store.async_load()
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Failed to load Latter audit log for site '%s': %s", self.site_id, err)
            self._loaded = True
            return
        loaded_rows: list[AuditEntryDict] = []
        if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
            for item in raw["entries"]:
                norm = _normalize_entry(item, self.site_id)
                if norm is not None:
                    loaded_rows.append(norm)
        # Preserve any entries recorded before load finished (append after disk rows)
        if self._entries:
            loaded_rows.extend(self._entries)
        self._entries = deque(loaded_rows[-self._max_entries :], maxlen=self._max_entries)
        self._loaded = True

    def record(
        self,
        *,
        action: str,
        message: str,
        level: str = "INFO",
        category: str = "admin",
        actor_user_id: str | None = None,
        actor_role: str = "admin",
        actor_origin: str = "studio",
        target: str = "",
        outcome: str = "ok",
    ) -> AuditEntryDict:
        """Append a bounded audit record and schedule debounced persistence."""
        entry: AuditEntryDict = {
            "ts": dt_util.utcnow().isoformat(timespec="seconds"),
            "level": str(level or "INFO").upper()[:12],
            "category": str(category or "admin").strip()[:32],
            "action": str(action or "").strip()[:64],
            "actor_user_id": str(actor_user_id or "")[:64],
            "actor_role": str(actor_role or "admin")[:16],
            "actor_origin": str(actor_origin or "studio")[:16],
            "site_id": self.site_id,
            "target": str(target or "")[:64],
            "outcome": str(outcome or "ok")[:32],
            "message": str(message or "")[:_MAX_MESSAGE_LEN],
        }
        self._entries.append(entry)
        self._dirty = True
        if not self._closed:
            self._store.async_delay_save(self._serialize, _AUDIT_SAVE_DELAY_S)
        return entry

    def entries(self, *, limit: int | None = None) -> list[AuditEntryDict]:
        """Return audit records in chronological order (optionally capped to newest `limit`)."""
        rows = list(self._entries)
        if limit is not None and limit >= 0:
            return rows[-limit:] if limit > 0 else []
        return rows

    def as_internal_log_rows(self) -> list[dict[str, str]]:
        """Format persisted audit entries for Studio's combined System & Audit log view."""
        out: list[dict[str, str]] = []
        for rec in self._entries:
            actor_tag = rec["actor_origin"]
            if rec["actor_user_id"]:
                actor_tag = f"{actor_tag}:{rec['actor_user_id'][:12]}"
            tgt = f" ({rec['target']})" if rec["target"] else ""
            out.append(
                {
                    "ts": rec["ts"],
                    "level": rec["level"],
                    "source": f"audit.{rec['category']}",
                    "message": f"[{actor_tag}/{rec['actor_role']}] {rec['action']}{tgt} -> {rec['outcome']}: {rec['message']}",
                }
            )
        return out

    async def async_flush(self, *, close: bool = False) -> None:
        """Persist any dirty audit entries immediately (and optionally close for unload)."""
        if close:
            self._closed = True
        if self._dirty:
            try:
                await self._store.async_save(self._serialize())
                self._dirty = False
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning(
                    "Failed to persist Latter audit log for site '%s': %s",
                    self.site_id,
                    err,
                )
        if close:
            self._entries.clear()
            self._loaded = False

    def clear(self) -> None:
        """Clear buffered audit entries and schedule empty persistence."""
        self._entries.clear()
        self._dirty = True
        if not self._closed:
            self._store.async_delay_save(self._serialize, _AUDIT_SAVE_DELAY_S)


def get_audit_store(
    hass: HomeAssistant, site_id: str = DEFAULT_SITE_ID
) -> SecurityAuditStore:
    """Return (or lazily create) the site-scoped `SecurityAuditStore` on `SiteRuntime`."""
    site = get_site_runtime(hass, site_id)
    if not isinstance(site.audit_store, SecurityAuditStore):
        site.audit_store = SecurityAuditStore(hass, site.site_id)
    return site.audit_store


def peek_audit_store(
    hass: HomeAssistant, site_id: str = DEFAULT_SITE_ID
) -> SecurityAuditStore | None:
    """Return the initialized `SecurityAuditStore` for `site_id`, or `None`."""
    site = peek_site_runtime(hass, site_id)
    if site is None:
        return None
    return site.audit_store if isinstance(site.audit_store, SecurityAuditStore) else None


def iter_audit_stores(
    hass: HomeAssistant, *, site_id: str | None = None
) -> list[SecurityAuditStore]:
    """Return initialized `SecurityAuditStore` instances (filtered to `site_id` unless None/`'*'`)."""
    raw_site = str(site_id or "").strip()
    if raw_site and raw_site != "*":
        store = peek_audit_store(hass, raw_site)
        return [store] if store is not None else []
    return [
        site.audit_store
        for site in iter_site_runtimes(hass)
        if isinstance(site.audit_store, SecurityAuditStore)
    ]
