/**
 * Pure alarm-slot wire parser, serializer, and duration formatter.
 * Wire format: 0..6 semicolon-separated `HH:MM|<enabled 0|1>|<recurrence 0..3>` records.
 */

import { MAX_ALARM_SLOTS } from "../constants.js";

export interface AlarmSlotView {
  time: string;
  enabled: boolean;
  recurrence: number;
}

export const DEFAULT_ALARM_SLOTS: readonly AlarmSlotView[] = [
  { time: "07:00", enabled: false, recurrence: 1 },
  { time: "08:30", enabled: false, recurrence: 2 },
];

function parseSingleAlarmSlot(segRaw: string | undefined): AlarmSlotView | null {
  const seg = (segRaw || "").trim();
  const m = /^(\d{1,2}):(\d{2})\|([01])\|([0-3])$/.exec(seg);
  if (!m) {
    return null;
  }
  const hh = Number(m[1]);
  const mm = Number(m[2]);
  if (hh < 0 || hh > 23 || mm < 0 || mm > 59) {
    return null;
  }
  return {
    time: `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`,
    enabled: m[3] === "1",
    recurrence: Number(m[4]),
  };
}

export function parseAlarmsSummary(raw: unknown): AlarmSlotView[] {
  if (raw === undefined || raw === null) {
    return DEFAULT_ALARM_SLOTS.map((s) => ({ ...s }));
  }
  const text = String(raw).trim();
  if (!text) {
    return [];
  }
  const parts = text
    .split(";")
    .map((p) => p.trim())
    .filter((p) => p.length > 0)
    .slice(0, MAX_ALARM_SLOTS);
  if (parts.length === 0) {
    return [];
  }
  const parsed: AlarmSlotView[] = [];
  for (const part of parts) {
    const slot = parseSingleAlarmSlot(part);
    if (!slot) {
      return DEFAULT_ALARM_SLOTS.map((s) => ({ ...s }));
    }
    parsed.push(slot);
  }
  return parsed;
}

export function serializeAlarmsSummary(slots: ReadonlyArray<AlarmSlotView>): string {
  return slots
    .slice(0, MAX_ALARM_SLOTS)
    .map((s) => `${s.time}|${s.enabled ? 1 : 0}|${s.recurrence}`)
    .join(";");
}

export function formatClockDuration(rawSec: unknown): string {
  const sec = Math.max(0, Math.floor(Number(rawSec) || 0));
  const hh = Math.floor(sec / 3600);
  const mm = Math.floor((sec % 3600) / 60);
  const ss = sec % 60;
  if (hh > 0) {
    return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
  }
  return `${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
}
