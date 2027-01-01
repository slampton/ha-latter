/**
 * Regression unit tests for Studio static guardrails (`build/guardrails.mjs`, `HS-23`, `C1`, `C3`, `C4`, `H9`, `M14`, `L6`).
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { describe, it } from "node:test";
import { fileURLToPath } from "node:url";

interface GuardrailEntry {
  label: string;
  relFromFrontend?: string;
  text: string;
}

interface GuardrailMod {
  MAX_EAGER_INITIAL_BROTLI_BYTES: number;
  checkInitialBundleBudget(
    metafile: unknown,
    allBuiltBundles: Array<{ label: string; text: string }>,
    errors: string[],
    budgetBytes?: number,
  ): number | undefined;
  checkStudioCssTokens(item: GuardrailEntry, errors: string[]): void;
  checkInlineStyles(item: GuardrailEntry, errors: string[]): void;
  checkSettingsRowDescIds(item: GuardrailEntry, errors: string[]): void;
  checkDecorativeHaIcons(item: GuardrailEntry, errors: string[]): void;
  checkReducedMotionSmoothScroll(item: GuardrailEntry, errors: string[]): void;
  checkDialogLivePoliteRegions(item: GuardrailEntry, errors: string[]): void;
  checkStudioContractLimits(entries: GuardrailEntry[], errors: string[]): void;
  checkStudioI18nContractParity(
    frontendDir: string,
    entries: GuardrailEntry[],
    i18nData: {
      enStrings?: Record<string, string> | null;
      nonPrefLabels?: Record<string, string> | null;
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

    // 6. Audit finding #8: non-token tail after interpolation, bracket `.style[...]`, and `setAttribute("style", ...)`
    assert.ok(
      runCheck('const tpl = html`<div style="--x: ${val}; color: red"></div>`;').length > 0,
      'must reject style="--x: ${val}; color: red"',
    );
    assert.ok(
      runCheck('el.style["color"] = "red";').length > 0,
      'must reject el.style["color"] = "red"',
    );
    assert.ok(
      runCheck('el.setAttribute("style", "color: red");').length > 0,
      'must reject el.setAttribute("style", "color: red")',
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

  it("enforces AST-based static guardrails (CSS tokens, row desc IDs, a11y, reduced motion, selects, dialogs, contract limits)", async () => {
    const modPath = "../../build/guardrails.mjs";
    const g = (await import(modPath)) as GuardrailMod;

    // (a) AST CSS token check ([STUDIO TOKENS]): rejects raw font-size inside css`...`, ignores regular strings/comments
    const tokErr: string[] = [];
    g.checkStudioCssTokens(
      {
        label: "frontend_src/src/styles/synthetic.ts",
        relFromFrontend: "src/styles/synthetic.ts",
        text: 'const s = css`.bad { font-size: 14px; }`;',
      },
      tokErr,
    );
    assert.equal(tokErr.length, 1);
    assert.match(tokErr[0]!, /STUDIO TOKENS/);

    const tokOk: string[] = [];
    g.checkStudioCssTokens(
      {
        label: "frontend_src/src/styles/synthetic.ts",
        relFromFrontend: "src/styles/synthetic.ts",
        text: `
          const note = "font-size: 14px; in a plain string is ignored";
          const s = css\`:host { font-size: var(--studio-fs-body); } button { font-size: inherit; }\`;
        `,
      },
      tokOk,
    );
    assert.deepEqual(tokOk, []);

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

    // (g) Require [data-dialog-live-polite] inside open <dialog class="studio-dialog"> (C3, immune to => in attrs)
    const dlgErr: string[] = [];
    g.checkDialogLivePoliteRegions(
      {
        label: "synthetic.ts",
        text: 'return html`<dialog id="m" @cancel=${() => close()} class="studio-dialog"><div class="dialog-body">Hi</div></dialog>`;',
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
          `,
        },
      ],
      limErr,
    );
    assert.equal(limErr.length, 2);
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

    // (j) True eager initial Brotli budget ([STUDIO BUNDLE BUDGET] <= 80 KB across entry + static chunk imports)
    assert.equal(g.MAX_EAGER_INITIAL_BROTLI_BYTES, 80 * 1024);
    const meta = {
      outputs: {
        "out/latter-studio.js": {
          imports: [
            { path: "out/latter-studio-chunk-shared.js", kind: "import-statement" },
            { path: "out/latter-studio-chunk-lazy.js", kind: "dynamic-import" },
          ],
          inputs: { "src/latter-studio.ts": { bytesInOutput: 100 } },
        },
        "out/latter-studio-chunk-shared.js": {
          imports: [],
          inputs: { "src/state/core-store.ts": { bytesInOutput: 100 } },
        },
        "out/latter-studio-chunk-lazy.js": {
          imports: [],
          inputs: { "src/mdi-catalog.ts": { bytesInOutput: 100 } },
        },
      },
    };
    const bundles = [
      { label: "out/latter-studio.js", text: "export const a = 1;" },
      { label: "out/latter-studio-chunk-shared.js", text: "export const b = 2;" },
      { label: "out/latter-studio-chunk-lazy.js", text: "x".repeat(500_000) },
    ];
    const budgetOk: string[] = [];
    const eagerBytes = g.checkInitialBundleBudget(meta, bundles, budgetOk);
    assert.deepEqual(budgetOk, []);
    assert.ok(typeof eagerBytes === "number" && eagerBytes > 0 && eagerBytes < 1024);

    const budgetExceeded: string[] = [];
    g.checkInitialBundleBudget(meta, bundles, budgetExceeded, 10);
    assert.equal(budgetExceeded.length, 1);
    assert.match(budgetExceeded[0]!, /STUDIO BUNDLE BUDGET/);
  });

  it("builds slim entry + coarse lazy chunks via stock esbuild with .gz/.br siblings", async () => {
    const buildModPath = "../../build.mjs";
    const buildMod = (await import(buildModPath)) as Record<string, unknown>;
    assert.equal("minifyLitTemplatesInSource" in buildMod, false);

    const frontendDir = path.resolve(
      path.dirname(fileURLToPath(import.meta.url)),
      "..",
      "..",
      "..",
      "custom_components",
      "latter",
      "frontend",
    );
    const entryBr = fs.readFileSync(path.join(frontendDir, "latter-studio.js.br")).length;
    assert.ok(entryBr < 16 * 1024, `Expected slim entry chunk < 16 KB .br, got ${entryBr} B`);

    const jsFiles = fs
      .readdirSync(frontendDir)
      .filter((f) => f.startsWith("latter-studio") && f.endsWith(".js"));
    assert.ok(jsFiles.includes("latter-studio.js"));
    assert.ok(jsFiles.includes("latter-studio-mdi.js"));
    const lazyChunks = jsFiles.filter((f) => f.startsWith("latter-studio-chunk-"));
    assert.ok(
      lazyChunks.length >= 3 && lazyChunks.length <= 10,
      `Expected 3..10 coarse lazy chunks, got ${lazyChunks.length}`,
    );
    for (const jsFile of jsFiles) {
      assert.ok(fs.existsSync(path.join(frontendDir, `${jsFile}.gz`)), `Missing .gz for ${jsFile}`);
      assert.ok(fs.existsSync(path.join(frontendDir, `${jsFile}.br`)), `Missing .br for ${jsFile}`);
    }
  });
});
