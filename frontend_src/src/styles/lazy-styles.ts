/**
 * Lazy ShadowRoot StyleSheet Injector (`ensureLazyRootStyles`, `D-078`, `D-111`).
 *
 * Adopts view-specific `DATA_STYLES` and modal-specific `DIALOG_STYLES` into `<latter-studio>`'s
 * ShadowRoot on first lazy chunk load while preserving `FORCED_COLORS_STYLES` as the final
 * cascade override.
 */

import type { CSSResult } from "../lib/lit.js";
import { FORCED_COLORS_STYLES } from "./tokens.js";

const adoptedKeysByRoot = new WeakMap<ShadowRoot, Set<string>>();

export function ensureLazyRootStyles(
  host: HTMLElement | null | undefined,
  key: string,
  cssResult: CSSResult,
): void {
  const root =
    (host as unknown as { renderRoot?: ShadowRoot | null } | null)?.renderRoot ??
    host?.shadowRoot ??
    null;
  if (!root) return;
  let seen = adoptedKeysByRoot.get(root);
  if (!seen) {
    seen = new Set<string>();
    adoptedKeysByRoot.set(root, seen);
  }
  if (seen.has(key)) return;
  seen.add(key);

  const sheet = cssResult.styleSheet;
  const forcedSheet = FORCED_COLORS_STYLES.styleSheet;
  if (sheet && Array.isArray(root.adoptedStyleSheets)) {
    const cur = [...root.adoptedStyleSheets];
    if (!cur.includes(sheet)) {
      if (forcedSheet) {
        const forcedIdx = cur.indexOf(forcedSheet);
        if (forcedIdx >= 0) {
          cur.splice(forcedIdx, 0, sheet);
        } else {
          cur.push(sheet, forcedSheet);
        }
      } else {
        cur.push(sheet);
      }
      root.adoptedStyleSheets = cur;
    }
    return;
  }

  if (typeof document !== "undefined" && typeof root.appendChild === "function") {
    const styleEl = document.createElement("style");
    styleEl.dataset.lazyStyle = key;
    styleEl.textContent = `${cssResult.cssText}\n${FORCED_COLORS_STYLES.cssText}`;
    root.appendChild(styleEl);
  }
}
