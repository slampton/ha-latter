/**
 * Pure World Clocks wire parser, serializer, and UTF-8 byte-bounded label sanitizer (`D-038`).
 * Wire format: `<label>|<iana>;<label>|<iana>;...` (up to `MAX_WORLD_CLOCKS` zones, excluding pinned UTC).
 */

import { MAX_WORLD_CLOCKS, PROTOCOL_LIMITS } from "../constants.js";
import { sanitizeWireLabel } from "../utils/format.js";

export interface WorldClockItemView {
  label: string;
  iana: string;
}

export const PINNED_UTC_ZONES: ReadonlySet<string> = new Set([
  "UTC",
  "Etc/UTC",
  "GMT",
  "Etc/GMT",
  "Etc/GMT+0",
  "Etc/GMT-0",
  "Etc/GMT0",
]);

export const IANA_ZONE_PATTERN = /^[A-Za-z0-9_+-]+(?:\/[A-Za-z0-9_+-]+)+$/;

export function isValidWorldClockZone(iana: string): boolean {
  const clean = String(iana || "").trim();
  return Boolean(clean && !PINNED_UTC_ZONES.has(clean) && IANA_ZONE_PATTERN.test(clean));
}

export function sanitizeClockLabel(
  raw: unknown,
  maxBytes: number = PROTOCOL_LIMITS.clock_label_max_bytes,
  trimEdges = true,
): string {
  return sanitizeWireLabel(raw, {
    maxLength: maxBytes,
    byteLimit: true,
    trimEdges,
    disallowSemicolon: true,
  });
}

export function fallbackLabelForIana(iana: string): string {
  const tail = iana.split("/").pop() || iana;
  return sanitizeClockLabel(tail.replace(/_/g, " ")) || iana;
}

export function parseWorldClocksSpec(raw: unknown): WorldClockItemView[] {
  const out: WorldClockItemView[] = [];
  const seen = new Set<string>();
  for (const part of String(raw ?? "").split(";")) {
    const rec = part.trim();
    if (!rec) continue;
    const pipeIdx = rec.indexOf("|");
    if (pipeIdx < 0) continue;
    const rawLbl = rec.slice(0, pipeIdx);
    const iana = rec.slice(pipeIdx + 1).trim();
    if (!isValidWorldClockZone(iana)) {
      continue;
    }
    const label = sanitizeClockLabel(rawLbl) || fallbackLabelForIana(iana);
    const dedupKey = `${label.toLowerCase()}|${iana}`;
    if (seen.has(dedupKey)) continue;
    seen.add(dedupKey);
    out.push({ label, iana });
    if (out.length >= MAX_WORLD_CLOCKS) break;
  }
  return out;
}

export function serializeWorldClocksSpec(items: ReadonlyArray<WorldClockItemView>): string {
  return items
    .slice(0, MAX_WORLD_CLOCKS)
    .map((item) => {
      const cleaned = sanitizeClockLabel(item.label);
      return cleaned ? `${cleaned}|${item.iana}` : "";
    })
    .filter(Boolean)
    .join(";");
}
