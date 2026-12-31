/**
 * Composed Full Shell Stylesheet (`STUDIO_STYLES`, `docs/studio-design.md` §3, `D-061`, `D-078`).
 *
 * Kept separate from `tokens.ts` so lazy-loaded feature islands importing `TOKEN_STYLES` or
 * `FORCED_COLORS_STYLES` never pull all 6 stylesheets into the shared eager chunk.
 * `${FORCED_COLORS_STYLES}` MUST remain the final interpolation (`[STUDIO FORCED-COLORS]`).
 */

import { css } from "../lib/lit.js";
import { CARD_STYLES } from "./cards.js";
import { CONTROL_STYLES } from "./controls.js";
import { DATA_STYLES } from "./data.js";
import { DIALOG_STYLES } from "./dialogs.js";
import { LAYOUT_STYLES } from "./layout.js";
import { FORCED_COLORS_STYLES, TOKEN_STYLES } from "./tokens.js";

export const STUDIO_STYLES = css`
  ${TOKEN_STYLES}
  ${LAYOUT_STYLES}
  ${CARD_STYLES}
  ${CONTROL_STYLES}
  ${DATA_STYLES}
  ${DIALOG_STYLES}
  ${FORCED_COLORS_STYLES}
`;
