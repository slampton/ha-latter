/**
 * Regression unit tests for Studio static guardrails (`build/guardrails.mjs`, `HS-23`).
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";

interface GuardrailMod {
  checkInlineStyles(
    item: { label: string; text: string },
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
});
