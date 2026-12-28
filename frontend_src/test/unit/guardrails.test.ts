/**
 * Regression unit tests for Studio static guardrails (`build/guardrails.mjs`, `HS-23`, `C1`, `C3`, `C4`, `H9`, `M14`, `L6`).
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";

interface GuardrailEntry {
  label: string;
  relFromFrontend?: string;
  text: string;
}

interface GuardrailMod {
  checkInlineStyles(item: GuardrailEntry, errors: string[]): void;
  checkDuplicateCfgIds(entries: GuardrailEntry[], errors: string[]): void;
  checkSettingsRowDescIds(item: GuardrailEntry, errors: string[]): void;
  checkDecorativeHaIcons(item: GuardrailEntry, errors: string[]): void;
  checkReducedMotionSmoothScroll(item: GuardrailEntry, errors: string[]): void;
  checkModalLifecycleParity(storeText: string, routingText: string, errors: string[]): void;
  checkSelectEmptyOptionUsage(item: GuardrailEntry, errors: string[]): void;
  checkDialogLivePoliteRegions(item: GuardrailEntry, errors: string[]): void;
  checkStudioContractLimits(entries: GuardrailEntry[], errors: string[]): void;
  checkStudioI18nContractParity(
    frontendDir: string,
    entries: GuardrailEntry[],
    i18nData: {
      enStrings?: Record<string, string> | null;
      prefLabels?: Record<string, string> | null;
      prefOptionLabels?: Record<string, string> | null;
    } | null,
    errors: string[],
  ): void;
}

describe("Studio build guardrails ([STUDIO INLINE STYLES], HS-23)", () => {
  it("catches all 5 inline-style bypass forms and allows valid CSS custom properties", async () => {
    const modPath = "../../build/guardrails.mjs";
    const guardrails = (await import(modPath)) as GuardrailMod;

    const runCheck = (text: string): string[] => {
      const errors: string[] = [];
      guardrails.checkInlineStyles({ label: "synthetic.ts", text }, errors);
      return errors;
    };

    // 1. String literal inside style=${...} with non-token property after first --*
    assert.ok(
      runCheck('const tpl = html`<div style=${"--x: 1; color: red"}></div>`;').length > 0,
      "must reject style=${\"--x: 1; color: red\"}",
    );

    // 2. Template literal inside style=${...} with non-token property after ${x}
    assert.ok(
      runCheck("const tpl = html`<div style=${`--x: ${x}; color: red`}></div>`;").length > 0,
      "must reject style=${`--x: ${x}; color: red`}",
    );

    // 3. Variable assigned a mixed --* + non-token string or template literal
    assert.ok(
      runCheck(
        'const dyn = "--x: 1; color: red"; const tpl = html`<div style=${dyn}></div>`;',
      ).length > 0,
      'must reject const dyn = "--x: 1; color: red"; style=${dyn}',
    );
    assert.ok(
      runCheck(
        "const dyn = `--x: ${x}; color: red`; const tpl = html`<div style=${dyn}></div>`;",
      ).length > 0,
      "must reject const dyn = `--x: ${x}; color: red`; style=${dyn}",
    );

    // 4. Whitespace around `=` in quoted style = "..."
    assert.ok(
      runCheck('const tpl = html`<div style = "color: red"></div>`;').length > 0,
      'must reject style = "color: red"',
    );
    assert.ok(
      runCheck('const tpl = html`<div style = "--x: 1; color: red"></div>`;').length > 0,
      'must reject style = "--x: 1; color: red"',
    );

    // 5. Whitespace around `=` in expression style = ${arbitraryFn()}
    assert.ok(
      runCheck("const tpl = html`<div style = ${arbitraryFn()}></div>`;").length > 0,
      "must reject style = ${arbitraryFn()}",
    );

    // Valid token-only custom-property styles pass cleanly
    assert.deepEqual(
      runCheck(`
        const customAccentCss = shortcutAccentStyle(tile.item.accent);
        const sigStyle = \`--signal-pct: \${pct}%; --signal-tone: 1;\`;
        const tpl = html\`
          <div style="--grid-col: \${col}; --grid-row: \${row}; \${customAccentCss}"></div>
          <div style=\${sigStyle}></div>
          <div style=\${shortcutAccentStyle(accent) || nothing}></div>
          <div style=\${"--x: 1; --y: 2;"}></div>
        \`;
      `),
      [],
    );
  });

  it("enforces Wave 3 static guardrails (C1, C3, C4, H9, M14, L6)", async () => {
    const modPath = "../../build/guardrails.mjs";
    const g = (await import(modPath)) as GuardrailMod;

    // (a) Duplicate cfg-* IDs between src/views/ and src/components/dialogs/ (C4)
    const dupErrors: string[] = [];
    g.checkDuplicateCfgIds(
      [
        {
          label: "frontend_src/src/views/device-interface-view.ts",
          relFromFrontend: "src/views/device-interface-view.ts",
          text: 'const id = "cfg-time_format";',
        },
        {
          label: "frontend_src/src/components/dialogs/app-config.ts",
          relFromFrontend: "src/components/dialogs/app-config.ts",
          text: 'const id = "cfg-time_format"; renderPrefControlRow(store, pref);',
        },
      ],
      dupErrors,
    );
    assert.ok(
      dupErrors.some((e) => e.includes("[STUDIO DUPLICATE IDS]") && e.includes("cfg-time_format")),
      "must reject duplicate cfg-* ID shared between views and dialogs",
    );
    assert.ok(
      dupErrors.some((e) => e.includes("renderPrefControlRow")),
      "must reject renderPrefControlRow without idPrefix inside dialogs",
    );

    const dupClean: string[] = [];
    g.checkDuplicateCfgIds(
      [
        {
          label: "frontend_src/src/views/device-interface-view.ts",
          relFromFrontend: "src/views/device-interface-view.ts",
          text: 'const id = "cfg-time_format";',
        },
        {
          label: "frontend_src/src/components/dialogs/app-config.ts",
          relFromFrontend: "src/components/dialogs/app-config.ts",
          text: 'const id = "cfg-modal-time_format"; renderPrefControlRow(store, pref, { idPrefix: "cfg-modal-" });',
        },
      ],
      dupClean,
    );
    assert.deepEqual(dupClean, []);

    // (b) renderSettingsRow with labelHtml + description without descId/id/forId/scopeKey (C4)
    const rowErr: string[] = [];
    g.checkSettingsRowDescIds(
      {
        label: "synthetic.ts",
        text: 'renderSettingsRow({ labelHtml: html`<span>Hex</span>`, description: html`<code>#FFF</code>`, control: btn });',
      },
      rowErr,
    );
    assert.equal(rowErr.length, 1);
    assert.match(rowErr[0]!, /STUDIO ROW DESC ID/);

    const rowOk: string[] = [];
    g.checkSettingsRowDescIds(
      {
        label: "synthetic.ts",
        text: `
          renderSettingsRow({ descId: "custom-1", labelHtml: html\`<span>Hex</span>\`, description: "Desc", control: btn });
          renderSettingsRow({ forId: "cfg-x", labelHtml: html\`<label for="cfg-x">X</label>\`, description: "Desc", control: inp });
          renderSettingsRow({ labelHtml: html\`<span>No desc</span>\`, control: btn });
        `,
      },
      rowOk,
    );
    assert.deepEqual(rowOk, []);

    // (c) Decorative <ha-icon> without aria-hidden="true" (L6)
    const iconErr: string[] = [];
    g.checkDecorativeHaIcons(
      {
        label: "synthetic.ts",
        text: 'const tpl = html`<ha-icon .icon=${iconSlug}></ha-icon><ha-icon icon="mdi:cog"></ha-icon>`;',
      },
      iconErr,
    );
    assert.equal(iconErr.length, 2);
    assert.match(iconErr[0]!, /STUDIO HA-ICON A11Y/);

    const iconOk: string[] = [];
    g.checkDecorativeHaIcons(
      {
        label: "synthetic.ts",
        text: 'const tpl = html`<ha-icon .icon=${iconSlug} aria-hidden="true"></ha-icon><ha-icon icon="mdi:cog" aria-label="Settings"></ha-icon>`;',
      },
      iconOk,
    );
    assert.deepEqual(iconOk, []);

    // (d) Unguarded behavior: "smooth" (M14)
    const smoothErr: string[] = [];
    g.checkReducedMotionSmoothScroll(
      {
        label: "synthetic.ts",
        text: 'el.scrollIntoView({ behavior: "smooth", block: "start" });',
      },
      smoothErr,
    );
    assert.equal(smoothErr.length, 1);
    assert.match(smoothErr[0]!, /STUDIO REDUCED MOTION/);

    const smoothTernaryNoCheck: string[] = [];
    g.checkReducedMotionSmoothScroll(
      {
        label: "synthetic.ts",
        text: 'el.scrollIntoView({ behavior: flag ? "auto" : "smooth" });',
      },
      smoothTernaryNoCheck,
    );
    assert.equal(smoothTernaryNoCheck.length, 1);

    const smoothOk: string[] = [];
    g.checkReducedMotionSmoothScroll(
      {
        label: "synthetic.ts",
        text: 'const rm = prefersReducedMotion(); el.scrollIntoView({ behavior: rm ? "auto" : "smooth" });',
      },
      smoothOk,
    );
    assert.deepEqual(smoothOk, []);

    // (e) Modal lifecycle parity between hasOpenModal, onActiveDeviceChangedOp, and hostDisconnected() (C1)
    const modalErr: string[] = [];
    g.checkModalLifecycleParity(
      `
        class StudioStore {
          get hasOpenModal(): boolean {
            return Boolean(this.confirmModal.open || this.orphanModal.open);
          }
          hostDisconnected(): void {
            this.confirmModal = empty();
          }
        }
      `,
      `
        export function onActiveDeviceChangedOp(store) {
          store.confirmModal = empty();
        }
      `,
      modalErr,
    );
    assert.equal(modalErr.length, 2);
    assert.ok(modalErr.some((e) => e.includes("orphanModal") && e.includes("hostDisconnected")));
    assert.ok(modalErr.some((e) => e.includes("orphanModal") && e.includes("onActiveDeviceChangedOp")));

    const modalOk: string[] = [];
    g.checkModalLifecycleParity(
      `
        class StudioStore {
          get hasOpenModal(): boolean {
            return Boolean(this.confirmModal.open || this.addBleModal.open);
          }
          hostDisconnected(): void {
            this.confirmModal = empty();
            this.addBleModal = empty();
          }
        }
      `,
      `
        function clearTransientRouteState(store) {
          store.addBleModal = empty();
        }
        export function onActiveDeviceChangedOp(store) {
          store.confirmModal = empty();
          clearTransientRouteState(store, false);
        }
      `,
      modalOk,
    );
    assert.deepEqual(modalOk, []);

    // (f) Forbid emptyOptionLabel: ... ? undefined : ... on renderSelectRow / renderSelectOptions (H9)
    const selErr: string[] = [];
    g.checkSelectEmptyOptionUsage(
      {
        label: "synthetic.ts",
        text: `
          renderSelectRow({ id: "x", label: "Speaker", value: v, choices: cs, emptyOptionLabel: hasLocal ? undefined : "Auto", onChange });
          renderSelectOptions(cs, cur, hasLocal ? undefined : "Auto");
          renderSelectOptions(cs, cur, { emptyOptionLabel: hasLocal ? undefined : "Auto" });
        `,
      },
      selErr,
    );
    assert.equal(selErr.length, 3);
    assert.match(selErr[0]!, /STUDIO SELECT EMPTY OPTION/);

    const selOk: string[] = [];
    g.checkSelectEmptyOptionUsage(
      {
        label: "synthetic.ts",
        text: `
          renderSelectRow({ id: "x", label: "Speaker", value: v, choices: cs, includeEmptyOption: !hasLocal, emptyOptionLabel: "Auto", onChange });
          renderSelectOptions(cs, cur, { includeEmptyOption: !hasLocal, emptyOptionLabel: "Auto" });
        `,
      },
      selOk,
    );
    assert.deepEqual(selOk, []);

    // (g) Require [data-dialog-live-polite] inside open <dialog class="studio-dialog"> (C3)
    const dlgErr: string[] = [];
    g.checkDialogLivePoliteRegions(
      {
        label: "synthetic.ts",
        text: 'return html`<dialog id="m" class="studio-dialog"><div class="dialog-body">Hi</div></dialog>`;',
      },
      dlgErr,
    );
    assert.equal(dlgErr.length, 1);
    assert.match(dlgErr[0]!, /STUDIO DIALOG LIVE REGION/);

    const dlgOk: string[] = [];
    g.checkDialogLivePoliteRegions(
      {
        label: "synthetic.ts",
        text: `
          const closed = html\`<dialog id="m" class="studio-dialog">\${nothing}</dialog>\`;
          const open = html\`<dialog id="m" class="studio-dialog"><div data-dialog-live-polite class="sr-only"></div><div class="dialog-body">Hi</div></dialog>\`;
        `,
      },
      dlgOk,
    );
    assert.deepEqual(dlgOk, []);

    // (h) Contract limit single-sourcing ([STUDIO CONTRACT LIMITS])
    const limErr: string[] = [];
    g.checkStudioContractLimits(
      [
        {
          label: "frontend_src/src/views/fake.ts",
          relFromFrontend: "src/views/fake.ts",
          text: `
            const MAX_PINNED_ITEMS = 96;
            const tpl = html\`<input maxlength="64" />\`;
            const cams = visibleCameras.slice(0, 4);
          `,
        },
      ],
      limErr,
    );
    assert.equal(limErr.length, 3);
    assert.ok(limErr.every((e) => e.includes("[STUDIO CONTRACT LIMITS]")));

    const limOk: string[] = [];
    g.checkStudioContractLimits(
      [
        {
          label: "frontend_src/src/views/fake.ts",
          relFromFrontend: "src/views/fake.ts",
          text: `
            const MAX_PINNED_ITEMS = PROTOCOL_LIMITS.pinned_items_max;
            const tpl = html\`<input maxlength=\${String(PROTOCOL_LIMITS.clock_label_max_bytes)} /><input maxlength="7" />\`;
            const cams = visibleCameras.slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max);
          `,
        },
      ],
      limOk,
    );
    assert.deepEqual(limOk, []);

    // (i) i18n contract parity ([STUDIO I18N CONTRACT PARITY])
    const i18nErr: string[] = [];
    g.checkStudioI18nContractParity(
      process.cwd(),
      [
        {
          label: "frontend_src/src/i18n/en.ts",
          relFromFrontend: "src/i18n/en.ts",
          text: `export const EN_STRINGS = {
            "a": "Up to 8 calendars",
            "b": "Maximum 4 world clocks added",
            "c": "Over 15 MB",
          } as const;`,
        },
      ],
      null,
      i18nErr,
    );
    assert.equal(i18nErr.length, 3);
    assert.ok(i18nErr.every((e) => e.includes("[STUDIO I18N CONTRACT PARITY]")));
  });
});
