/**
 * Studio Static Guardrails & Coarse Directory DAG Validator
 * Powered by TypeScript Compiler API (`ts.createSourceFile`) + Tarjan SCC over esbuild metafile (`D-078`, `D-111`).
 *
 * Canonical single owner for:
 * - Zero-cycle DAG & 4 coarse Studio directory boundaries (`leaves`, `state/*`, `components/*`, `views/*`)
 * - CSS token enforcement (`[STUDIO TOKENS]`) & inline style verification (`[STUDIO INLINE STYLES]`)
 * - WAI-ARIA & accessibility invariants (`renderSettingsRow` descId, decorative `<ha-icon>`, `<dialog>` live region, reduced motion, select emptyOptionLabel)
 * - Handoff targets, i18n key & placeholder parity, contract limits, forced-colors cascade order, and bundle hygiene
 */

import fs from "node:fs";
import path from "node:path";
import ts from "typescript";
import { brotliDeterministic } from "./assets.mjs";

const MAX_EAGER_INITIAL_BROTLI_BYTES = 128 * 1024;

const LEAF_EXACT_MODULES = new Set([
  "src/types.ts",
  "src/constants.ts",
  "src/protocol-schema.ts",
  "src/mdi-chunks.ts",
]);

function isLeafModule(rel) {
  return LEAF_EXACT_MODULES.has(rel) || rel.startsWith("src/styles/") || rel.startsWith("src/lib/");
}

function isTopLevelView(rel) {
  return rel.startsWith("src/views/") && !rel.slice("src/views/".length).includes("/");
}

function collectTsSourceFiles(srcDir) {
  const out = [];
  function walk(dir) {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) {
        walk(full);
      } else if (ent.isFile() && ent.name.endsWith(".ts")) {
        out.push(full);
      }
    }
  }
  walk(srcDir);
  return out.sort();
}

function parseTsSource(item) {
  if (!item.ast) {
    item.ast = ts.createSourceFile(
      item.relFromFrontend || item.label || "source.ts",
      item.text,
      ts.ScriptTarget.Latest,
      true,
      ts.ScriptKind.TS,
    );
  }
  return item.ast;
}

function visitAst(node, fn) {
  fn(node);
  ts.forEachChild(node, (child) => visitAst(child, fn));
}

function getCalleeName(expr) {
  if (ts.isIdentifier(expr)) return expr.text;
  if (ts.isPropertyAccessExpression(expr)) return expr.name.text;
  return "";
}

function getStringLiteralValue(node) {
  if (!node) return null;
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
    return node.text;
  }
  return null;
}

function stripTsCommentsViaScanner(sourceText) {
  const scanner = ts.createScanner(
    ts.ScriptTarget.Latest,
    false,
    ts.LanguageVariant.Standard,
    sourceText,
  );
  let out = "";
  let pos = 0;
  while (scanner.scan() !== ts.SyntaxKind.EndOfFileToken) {
    const kind = scanner.getToken();
    const start = scanner.getTokenPos();
    const end = scanner.getTextPos();
    if (
      kind === ts.SyntaxKind.SingleLineCommentTrivia ||
      kind === ts.SyntaxKind.MultiLineCommentTrivia
    ) {
      out += sourceText.slice(pos, start);
      pos = end;
    }
  }
  out += sourceText.slice(pos);
  return out;
}

/**
 * Deterministic Tarjan Strongly Connected Components (SCC) over a directed graph.
 */
function computeTarjanSccs(nodes, edgesByNode) {
  let index = 0;
  const indices = new Map();
  const lowlink = new Map();
  const onStack = new Set();
  const stack = [];
  const sccs = [];

  function strongConnect(v) {
    indices.set(v, index);
    lowlink.set(v, index);
    index += 1;
    stack.push(v);
    onStack.add(v);

    const neighbors = edgesByNode.get(v) || [];
    for (const w of neighbors) {
      if (!indices.has(w)) {
        strongConnect(w);
        lowlink.set(v, Math.min(lowlink.get(v), lowlink.get(w)));
      } else if (onStack.has(w)) {
        lowlink.set(v, Math.min(lowlink.get(v), indices.get(w)));
      }
    }

    if (lowlink.get(v) === indices.get(v)) {
      const component = [];
      while (stack.length > 0) {
        const w = stack.pop();
        onStack.delete(w);
        component.push(w);
        if (w === v) break;
      }
      sccs.push(component);
    }
  }

  for (const node of nodes) {
    if (!indices.has(node)) {
      strongConnect(node);
    }
  }
  return sccs;
}

/**
 * Validates Tarjan SCC 0-cycle DAG, 4 coarse Studio directory boundaries,
 * and external bare package allowlist (`lit`, `lit/*`) directly from esbuild `metafile.inputs`.
 */
export function runStudioDagGuardrails(metafile, errors) {
  const inputs = metafile?.inputs;
  if (!inputs || typeof inputs !== "object") {
    errors.push("[STUDIO DAG] Missing esbuild metafile.inputs");
    return;
  }

  const normalizedInputs = new Map();
  for (const [rawKey, info] of Object.entries(inputs)) {
    const rel = rawKey.replace(/\\/g, "/");
    if (rel.startsWith("src/")) {
      normalizedInputs.set(rel, info);
    }
  }

  const nodes = [...normalizedInputs.keys()].sort();
  const nodeSet = new Set(nodes);
  const edgesByNode = new Map(nodes.map((n) => [n, []]));

  for (const rel of nodes) {
    const info = normalizedInputs.get(rel);
    const seenTargets = new Set();

    for (const imp of info?.imports || []) {
      const orig = typeof imp.original === "string" ? imp.original : "";
      const target = typeof imp.path === "string" ? imp.path.replace(/\\/g, "/") : "";

      if (orig && !orig.startsWith(".")) {
        if (orig !== "lit" && !orig.startsWith("lit/")) {
          errors.push(
            `[STUDIO DAG] Forbidden external package import "${orig}" in ${rel} (only "lit" and "lit/*" allowed)`,
          );
        }
        continue;
      }

      if (imp.external) {
        if (!orig.startsWith("./latter-studio-mdi.js")) {
          errors.push(`[STUDIO DAG] Unexpected external import "${orig || target}" in ${rel}`);
        }
        continue;
      }

      if (!target || !nodeSet.has(target)) {
        continue;
      }

      if (target === rel) {
        errors.push(`[STUDIO DAG] Self-import detected in ${rel}`);
        continue;
      }

      if (!seenTargets.has(target)) {
        seenTargets.add(target);
        edgesByNode.get(rel).push(target);
      }

      // (a) Leaf modules never import state, api, components, views, or shell
      if (
        isLeafModule(rel) &&
        (target.startsWith("src/state/") ||
          target.startsWith("src/api/") ||
          target.startsWith("src/components/") ||
          target.startsWith("src/views/") ||
          target === "src/latter-studio.ts")
      ) {
        errors.push(`[STUDIO DAG] Leaf boundary violation: ${rel} -> ${target}`);
      }

      // (b) state/* never imports components, views, or shell; sub-controllers never import store.ts
      if (rel.startsWith("src/state/")) {
        if (
          target.startsWith("src/components/") ||
          target.startsWith("src/views/") ||
          target === "src/latter-studio.ts"
        ) {
          errors.push(`[STUDIO DAG] State boundary violation: ${rel} -> ${target}`);
        }
        if (rel !== "src/state/store.ts" && target === "src/state/store.ts") {
          errors.push(
            `[STUDIO DAG] State sub-controller must not import store.ts: ${rel} -> ${target}`,
          );
        }
      }

      // (c) components/* never imports views/* or shell
      if (
        rel.startsWith("src/components/") &&
        (target.startsWith("src/views/") || target === "src/latter-studio.ts")
      ) {
        errors.push(`[STUDIO DAG] Component boundary violation: ${rel} -> ${target}`);
      }

      // (d) views/* never imports shell; top-level views/*.ts (except index.ts) never import sibling top-level views/*.ts
      if (rel.startsWith("src/views/")) {
        if (target === "src/latter-studio.ts") {
          errors.push(`[STUDIO DAG] View boundary violation: ${rel} -> ${target}`);
        }
        if (rel !== "src/views/index.ts" && isTopLevelView(rel) && isTopLevelView(target)) {
          errors.push(
            `[STUDIO DAG] Sibling top-level view import forbidden: ${rel} -> ${target}`,
          );
        }
      }
    }
  }

  const sccs = computeTarjanSccs(nodes, edgesByNode);
  const cyclicSccs = sccs.filter((comp) => comp.length > 1);
  for (const comp of cyclicSccs) {
    errors.push(`[STUDIO DAG] Strongly connected cycle detected: ${comp.sort().join(" <-> ")}`);
  }
}

const DYNAMIC_I18N_PREFIXES = [
  "issue.",
  "dev_display.rot_",
  "dev_interface.activity_src_",
];

function extractObjectLiteralKeys(objNode) {
  const keys = new Set();
  let hasSpread = false;
  for (const prop of objNode.properties) {
    if (ts.isSpreadAssignment(prop)) {
      hasSpread = true;
      continue;
    }
    if (ts.isPropertyAssignment(prop) || ts.isShorthandPropertyAssignment(prop)) {
      const name = prop.name;
      if (ts.isIdentifier(name) || ts.isStringLiteral(name) || ts.isNumericLiteral(name)) {
        keys.add(name.text);
      }
    }
  }
  return { keys, hasSpread };
}

function runI18nGuardrails(sourceEntries, enStrings, errors) {
  if (!enStrings || typeof enStrings !== "object") {
    return;
  }

  const nonCatalogEntries = sourceEntries.filter(
    (e) => e.relFromFrontend !== "src/i18n/en.ts",
  );
  const combinedSource = nonCatalogEntries.map((e) => e.text).join("\n");

  // (a) Unused EN_STRINGS key hygiene check (respecting dynamic prefixes)
  for (const key of Object.keys(enStrings)) {
    if (DYNAMIC_I18N_PREFIXES.some((prefix) => key.startsWith(prefix))) {
      continue;
    }
    if (!combinedSource.includes(`"${key}"`) && !combinedSource.includes(`'${key}'`)) {
      errors.push(
        `[STUDIO I18N UNUSED] EN_STRINGS key "${key}" in src/i18n/en.ts is not referenced in src/`,
      );
    }
  }

  // (b) AST-powered t("key", { ... }) placeholder parity check
  const placeholdersByKey = new Map();
  for (const [key, tmpl] of Object.entries(enStrings)) {
    if (typeof tmpl !== "string") continue;
    const names = [...new Set([...tmpl.matchAll(/\{([a-zA-Z0-9_]+)\}/g)].map((m) => m[1]))];
    if (names.length > 0) {
      placeholdersByKey.set(key, names);
    }
  }

  const ALLOWED_T_RECEIVERS = new Set(["store", "this", "ctx", "opts", "s"]);

  for (const item of nonCatalogEntries) {
    const sf = parseTsSource(item);
    visitAst(sf, (node) => {
      if (!ts.isCallExpression(node)) return;
      const expr = node.expression;
      const isDirectT = ts.isIdentifier(expr) && expr.text === "t";
      const isMethodT =
        ts.isPropertyAccessExpression(expr) &&
        expr.name.text === "t" &&
        (expr.expression.kind === ts.SyntaxKind.ThisKeyword ||
          (ts.isIdentifier(expr.expression) && ALLOWED_T_RECEIVERS.has(expr.expression.text)) ||
          (ts.isPropertyAccessExpression(expr.expression) && expr.expression.name.text === "store"));
      if (!isDirectT && !isMethodT) return;

      const keyVal = getStringLiteralValue(node.arguments[0]);
      if (!keyVal) return;
      const required = placeholdersByKey.get(keyVal);
      if (!required) return;

      const varsArg = node.arguments[1];
      if (!varsArg) {
        errors.push(
          `[STUDIO I18N PLACEHOLDERS] ${item.label} calls t("${keyVal}") without required placeholder(s): ${required.join(", ")}`,
        );
        return;
      }
      if (
        (ts.isIdentifier(varsArg) && varsArg.text === "undefined") ||
        varsArg.kind === ts.SyntaxKind.NullKeyword
      ) {
        errors.push(
          `[STUDIO I18N PLACEHOLDERS] ${item.label} calls t("${keyVal}", ${varsArg.getText(sf)}) without required placeholder(s): ${required.join(", ")}`,
        );
        return;
      }
      if (!ts.isObjectLiteralExpression(varsArg)) return;
      const scanned = extractObjectLiteralKeys(varsArg);
      if (scanned.hasSpread) return;
      const missing = required.filter((name) => !scanned.keys.has(name));
      if (missing.length > 0) {
        errors.push(
          `[STUDIO I18N PLACEHOLDERS] ${item.label} calls t("${keyVal}", {...}) missing placeholder(s): ${missing.join(", ")}`,
        );
      }
    });
  }
}

function runForcedColorsOrderGuardrail(sourceEntries, errors) {
  const stylesEntry = sourceEntries.find(
    (e) => e.relFromFrontend === "src/styles/studio-styles.ts",
  );
  if (!stylesEntry) {
    errors.push("[STUDIO FORCED-COLORS] Missing src/styles/studio-styles.ts");
    return;
  }
  const stylesMatch = stylesEntry.text.match(
    /export\s+const\s+STUDIO_STYLES\s*=\s*css`([\s\S]*?)`/,
  );
  if (!stylesMatch) {
    errors.push(
      "[STUDIO FORCED-COLORS] Could not locate STUDIO_STYLES in src/styles/studio-styles.ts",
    );
    return;
  }
  const body = stylesMatch[1];
  const dialogPos = body.indexOf("${DIALOG_STYLES}");
  const forcedPos = body.indexOf("${FORCED_COLORS_STYLES}");
  if (dialogPos < 0 || forcedPos < 0 || forcedPos <= dialogPos) {
    errors.push(
      "[STUDIO FORCED-COLORS] src/styles/studio-styles.ts must place ${FORCED_COLORS_STYLES} after ${DIALOG_STYLES} in STUDIO_STYLES",
    );
    return;
  }
  const trailing = body.slice(forcedPos + "${FORCED_COLORS_STYLES}".length);
  if (/\$\{[A-Z0-9_]+_STYLES\}/.test(trailing)) {
    errors.push(
      "[STUDIO FORCED-COLORS] ${FORCED_COLORS_STYLES} must be the final stylesheet interpolation in STUDIO_STYLES",
    );
  }
}

function stripHostBlocksFromCss(cssText) {
  let out = "";
  let i = 0;
  const n = cssText.length;
  while (i < n) {
    const m = /:host(?:\s*\([^)]*\))?\s*\{/.exec(cssText.slice(i));
    if (!m) {
      out += cssText.slice(i);
      break;
    }
    out += cssText.slice(i, i + m.index);
    let j = i + m.index + m[0].length;
    let depth = 1;
    while (j < n && depth > 0) {
      if (cssText[j] === "{") depth += 1;
      else if (cssText[j] === "}") depth -= 1;
      j += 1;
    }
    i = j;
  }
  return out;
}

/**
 * Canonical `[STUDIO TOKENS]` AST check: inspects every `css\`...\`` tagged template literal
 * and bans literal `font-size` and color literals outside `:host` / `:host([dark])`.
 */
export function checkStudioCssTokens(item, errors) {
  const sf = parseTsSource(item);
  visitAst(sf, (node) => {
    if (!ts.isTaggedTemplateExpression(node)) return;
    if (!ts.isIdentifier(node.tag) || node.tag.text !== "css") return;
    const tpl = node.template;
    let rawCss = "";
    if (ts.isNoSubstitutionTemplateLiteral(tpl)) {
      rawCss = tpl.text;
    } else if (ts.isTemplateExpression(tpl)) {
      rawCss = tpl.head.text + tpl.templateSpans.map((sp) => sp.literal.text).join("");
    }
    if (!rawCss) return;
    const noComments = rawCss.replace(/\/\*[\s\S]*?\*\//g, "");
    const bodyCss = stripHostBlocksFromCss(noComments);
    if (/\bfont-size\s*:(?!\s*(?:var\(|inherit\b|100%\b))/.test(bodyCss)) {
      errors.push(`[STUDIO TOKENS] ${item.label} uses literal font-size outside :host`);
    }
    if (/#[0-9a-fA-F]{3,8}\b|\brgba?\s*\(/.test(bodyCss)) {
      errors.push(`[STUDIO TOKENS] ${item.label} uses color literal outside :host`);
    }
  });
}

const ALLOWED_TOKEN_STYLE_HELPERS = new Set(["shortcutAccentStyle"]);

export const BANNED_INLINE_STYLE_RE =
  /\bstyle\s*=\s*["'](?!\s*--|\s*\$\{)|\bstyle\s*=\s*["']\s*\$\{\s*["'`](?!\s*--)|\bstyle\s*=\s*\$\{\s*["'`](?!\s*--)|\.style\.(?!setProperty\(["']--)|\bstyle\.cssText\b/;

function collectIdentInitExpressions(sf) {
  const map = new Map();
  visitAst(sf, (node) => {
    if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) && node.initializer) {
      const list = map.get(node.name.text) || [];
      list.push(node.initializer);
      map.set(node.name.text, list);
    } else if (
      ts.isBinaryExpression(node) &&
      node.operatorToken.kind === ts.SyntaxKind.EqualsToken &&
      ts.isIdentifier(node.left)
    ) {
      const list = map.get(node.left.text) || [];
      list.push(node.right);
      map.set(node.left.text, list);
    }
  });
  return map;
}

export function isValidTokenStyleCssString(cssBody) {
  const parts = cssBody
    .split(";")
    .map((s) => s.trim())
    .filter(Boolean);
  for (const seg of parts) {
    if (!/^--[A-Za-z0-9_-]+\s*:/.test(seg)) {
      return false;
    }
  }
  return true;
}

function isAllowedTokenStyleAstNode(node, initMap, visited = new Set()) {
  if (!node) return false;
  if (ts.isParenthesizedExpression(node)) {
    return isAllowedTokenStyleAstNode(node.expression, initMap, visited);
  }
  if (ts.isAsExpression(node) || ts.isSatisfiesExpression(node)) {
    return isAllowedTokenStyleAstNode(node.expression, initMap, visited);
  }
  if (ts.isIdentifier(node) && node.text === "nothing") {
    return true;
  }
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
    return isValidTokenStyleCssString(node.text);
  }
  if (ts.isTemplateExpression(node)) {
    // Check each static segment around interpolations: declarations must start with `--*:`
    // or interpolate another verified token style expression at a declaration boundary.
    const checkQuasi = (text, afterExpr) => {
      const segs = text.split(";");
      for (let idx = 0; idx < segs.length; idx += 1) {
        const seg = segs[idx].trim();
        if (!seg) continue;
        if (idx === 0 && afterExpr) continue; // continuation of value after `--prop: ${expr}`
        if (!/^--[A-Za-z0-9_-]+\s*:/.test(seg)) {
          return false;
        }
      }
      return true;
    };
    if (!checkQuasi(node.head.text, false)) return false;
    let prevText = node.head.text;
    for (const span of node.templateSpans) {
      const trimmedPrev = prevText.trim();
      const atDeclBoundary = trimmedPrev === "" || trimmedPrev.endsWith(";");
      if (atDeclBoundary) {
        if (!isAllowedTokenStyleAstNode(span.expression, initMap, visited)) {
          return false;
        }
      }
      if (!checkQuasi(span.literal.text, !atDeclBoundary)) return false;
      prevText = span.literal.text;
    }
    return true;
  }
  if (
    ts.isBinaryExpression(node) &&
    (node.operatorToken.kind === ts.SyntaxKind.BarBarToken ||
      node.operatorToken.kind === ts.SyntaxKind.QuestionQuestionToken)
  ) {
    return (
      isAllowedTokenStyleAstNode(node.left, initMap, visited) &&
      isAllowedTokenStyleAstNode(node.right, initMap, visited)
    );
  }
  if (ts.isConditionalExpression(node)) {
    return (
      isAllowedTokenStyleAstNode(node.whenTrue, initMap, visited) &&
      isAllowedTokenStyleAstNode(node.whenFalse, initMap, visited)
    );
  }
  if (ts.isCallExpression(node)) {
    return ALLOWED_TOKEN_STYLE_HELPERS.has(getCalleeName(node.expression));
  }
  if (ts.isIdentifier(node)) {
    if (visited.has(node.text)) return false;
    const inits = initMap.get(node.text);
    if (!inits || inits.length === 0) return false;
    const nextVisited = new Set(visited);
    nextVisited.add(node.text);
    return inits.every((initNode) => isAllowedTokenStyleAstNode(initNode, initMap, nextVisited));
  }
  return false;
}

/**
 * AST-powered `[STUDIO INLINE STYLES]` check across `html\`...\`` templates and `.style.*` accesses.
 */
export function checkInlineStyles(
  item,
  errors,
  bannedInlineStyleRe = BANNED_INLINE_STYLE_RE,
) {
  const sf = parseTsSource(item);
  const initMap = collectIdentInitExpressions(sf);

  // 1. Check imperative `.style.*`, `.style[...]`, and `.setAttribute("style", ...)` via AST
  visitAst(sf, (node) => {
    if (
      ts.isElementAccessExpression(node) &&
      ts.isPropertyAccessExpression(node.expression) &&
      node.expression.name.text === "style"
    ) {
      errors.push(
        `[STUDIO INLINE STYLES] ${item.label} uses non-token imperative .style[${node.argumentExpression.getText(sf)}]`,
      );
      return;
    }
    if (
      ts.isCallExpression(node) &&
      ts.isPropertyAccessExpression(node.expression) &&
      node.expression.name.text === "setAttribute"
    ) {
      const attrName = getStringLiteralValue(node.arguments[0]);
      if (attrName && attrName.toLowerCase() === "style") {
        const valNode = node.arguments[1];
        if (!valNode || !isAllowedTokenStyleAstNode(valNode, initMap)) {
          errors.push(
            `[STUDIO INLINE STYLES] ${item.label} calls setAttribute("style", ...) with non-token value`,
          );
        }
        return;
      }
    }
    if (
      ts.isPropertyAccessExpression(node) &&
      ts.isPropertyAccessExpression(node.expression) &&
      node.expression.name.text === "style"
    ) {
      const prop = node.name.text;
      if (prop === "setProperty") {
        const parent = node.parent;
        if (ts.isCallExpression(parent) && parent.expression === node) {
          const arg0 = getStringLiteralValue(parent.arguments[0]);
          if (arg0 && arg0.startsWith("--")) {
            return;
          }
        }
      }
      errors.push(
        `[STUDIO INLINE STYLES] ${item.label} uses non-token imperative .style.${prop}`,
      );
    }

    // 2. Inspect `html\`...\`` template literals for `style=...` bindings
    if (!ts.isTaggedTemplateExpression(node)) return;
    if (!ts.isIdentifier(node.tag) || node.tag.text !== "html") return;
    const tpl = node.template;

    const checkStaticStyleAttrs = (quasiText) => {
      for (const m of quasiText.matchAll(/\bstyle\s*=\s*(["'])([^"']*)\1/g)) {
        if (!isValidTokenStyleCssString(m[2])) {
          errors.push(
            `[STUDIO INLINE STYLES] ${item.label} uses non-token property inside style="...": ${m[2]}`,
          );
        }
      }
    };

    if (ts.isNoSubstitutionTemplateLiteral(tpl)) {
      checkStaticStyleAttrs(tpl.text);
      return;
    }

    checkStaticStyleAttrs(tpl.head.text);
    let prevText = tpl.head.text;
    let openStyleQuote = null;
    const detectOpenStyleQuote = (text) => {
      const m = /\bstyle\s*=\s*(["'])([^"']*)$/.exec(text);
      return m ? { quote: m[1], prefix: m[2] } : null;
    };
    const headOpen = detectOpenStyleQuote(prevText);
    if (headOpen) openStyleQuote = headOpen.quote;

    for (const span of tpl.templateSpans) {
      if (openStyleQuote === null && /\bstyle\s*=\s*$/.test(prevText)) {
        if (!isAllowedTokenStyleAstNode(span.expression, initMap)) {
          errors.push(
            `[STUDIO INLINE STYLES] ${item.label} binds style=\${${span.expression.getText(sf).trim()}} without a verified \`--*\` custom property string or allowlisted helper`,
          );
        }
      } else if (openStyleQuote !== null) {
        const prefixMatch = detectOpenStyleQuote(prevText);
        const prefix = prefixMatch ? prefixMatch.prefix : prevText;
        if (prefix.trim() === "" || prefix.trim().endsWith(";")) {
          if (!isAllowedTokenStyleAstNode(span.expression, initMap)) {
            errors.push(
              `[STUDIO INLINE STYLES] ${item.label} interpolates unverified \${${span.expression.getText(sf).trim()}} inside style="..."`,
            );
          }
        } else if (prefixMatch && !isValidTokenStyleCssString(prefix)) {
          errors.push(
            `[STUDIO INLINE STYLES] ${item.label} uses non-token property inside style="...": ${prefix}`,
          );
        }
        // Inspect the continuation inside the same style="..." attribute up to its closing quote
        const closeIdx = span.literal.text.indexOf(openStyleQuote);
        const insideStyle =
          closeIdx >= 0 ? span.literal.text.slice(0, closeIdx) : span.literal.text;
        const semiIdx = insideStyle.indexOf(";");
        if (semiIdx >= 0) {
          const tailDecls = insideStyle.slice(semiIdx + 1);
          if (tailDecls.trim() && !isValidTokenStyleCssString(tailDecls)) {
            errors.push(
              `[STUDIO INLINE STYLES] ${item.label} uses non-token property after interpolation inside style="...": ${tailDecls.trim()}`,
            );
          }
        }
        if (closeIdx >= 0) {
          openStyleQuote = null;
          const remainder = span.literal.text.slice(closeIdx + 1);
          checkStaticStyleAttrs(remainder);
          const nextOpen = detectOpenStyleQuote(remainder);
          if (nextOpen) openStyleQuote = nextOpen.quote;
        }
      } else {
        checkStaticStyleAttrs(span.literal.text);
        const nextOpen = detectOpenStyleQuote(span.literal.text);
        if (nextOpen) openStyleQuote = nextOpen.quote;
      }
      prevText = span.literal.text;
    }
  });

  // Preserve compatibility with callers passing a custom banned regex in unit tests
  if (bannedInlineStyleRe !== BANNED_INLINE_STYLE_RE) {
    const mStyle = item.text.match(bannedInlineStyleRe);
    if (mStyle) {
      errors.push(`[STUDIO INLINE STYLES] ${item.label} uses non-token inline style: ${mStyle[0]}`);
    }
  }
}

/**
 * AST check: require `descId`, `id`, `forId`, or `scopeKey` when `renderSettingsRow` receives
 * both `labelHtml` and `description` (`C4`).
 */
export function checkSettingsRowDescIds(item, errors) {
  const sf = parseTsSource(item);
  visitAst(sf, (node) => {
    if (!ts.isCallExpression(node)) return;
    if (getCalleeName(node.expression) !== "renderSettingsRow") return;
    const arg0 = node.arguments[0];
    if (!arg0 || !ts.isObjectLiteralExpression(arg0)) return;
    const scanned = extractObjectLiteralKeys(arg0);
    if (scanned.hasSpread) return;
    if (
      scanned.keys.has("labelHtml") &&
      scanned.keys.has("description") &&
      !scanned.keys.has("descId") &&
      !scanned.keys.has("id") &&
      !scanned.keys.has("forId") &&
      !scanned.keys.has("scopeKey")
    ) {
      errors.push(
        `[STUDIO ROW DESC ID] ${item.label} calls renderSettingsRow() with labelHtml and description without descId, id, forId, or scopeKey`,
      );
    }
  });
}

/**
 * Require `aria-hidden="true"` on decorative `<ha-icon>` elements inside `html\`...\`` (`L6`).
 */
export function checkDecorativeHaIcons(item, errors) {
  const sf = parseTsSource(item);
  visitAst(sf, (node) => {
    if (!ts.isTaggedTemplateExpression(node)) return;
    if (!ts.isIdentifier(node.tag) || node.tag.text !== "html") return;
    const rawHtml = node.template.getText(sf);
    for (const m of rawHtml.matchAll(/<ha-icon\b([^>]*)>/g)) {
      const attrs = m[1];
      const hasAriaHidden = /\baria-hidden\s*=\s*["']true["']/.test(attrs);
      const hasAccessibleName =
        /\baria-label\s*=/.test(attrs) || /\baria-labelledby\s*=/.test(attrs);
      if (!hasAriaHidden && !hasAccessibleName) {
        errors.push(
          `[STUDIO HA-ICON A11Y] ${item.label} renders decorative <ha-icon> without aria-hidden="true": ${m[0].replace(/\s+/g, " ").trim()}`,
        );
      }
    }
  });
}

/**
 * AST check: forbid unguarded `behavior: "smooth"` or CSS `scroll-behavior: smooth` (`M14`).
 */
export function checkReducedMotionSmoothScroll(item, errors) {
  const sf = parseTsSource(item);
  const code = stripTsCommentsViaScanner(item.text);
  const checksReducedMotion =
    /\bprefersReducedMotion\s*\(/.test(code) || /prefers-reduced-motion/.test(code);

  visitAst(sf, (node) => {
    if (
      ts.isPropertyAssignment(node) &&
      ts.isIdentifier(node.name) &&
      node.name.text === "behavior"
    ) {
      const lit = getStringLiteralValue(node.initializer);
      if (lit === "smooth") {
        errors.push(
          `[STUDIO REDUCED MOTION] ${item.label} uses unguarded behavior: "smooth"; gate with prefersReducedMotion()`,
        );
      } else if (
        node.initializer.getText(sf).includes('"smooth"') ||
        node.initializer.getText(sf).includes("'smooth'")
      ) {
        if (!checksReducedMotion) {
          errors.push(
            `[STUDIO REDUCED MOTION] ${item.label} uses smooth scroll behavior without checking prefersReducedMotion()`,
          );
        }
      }
    }
  });

  if (/\bscroll-behavior\s*:\s*smooth\b/.test(code) && !/prefers-reduced-motion/.test(code)) {
    errors.push(
      `[STUDIO REDUCED MOTION] ${item.label} uses unguarded scroll-behavior: smooth without prefers-reduced-motion`,
    );
  }
}

function isConditionalUndefinedExpr(node) {
  if (!node || !ts.isConditionalExpression(node)) return false;
  const isUndef = (n) => ts.isIdentifier(n) && n.text === "undefined";
  return isUndef(node.whenTrue) || isUndef(node.whenFalse);
}

/**
 * AST check: forbid conditional `undefined` in `emptyOptionLabel` on `renderSelectRow` /
 * `renderSelectOptions` (enforce explicit `includeEmptyOption`, `H9`).
 */
export function checkSelectEmptyOptionUsage(item, errors) {
  const sf = parseTsSource(item);
  visitAst(sf, (node) => {
    if (!ts.isCallExpression(node)) return;
    const fnName = getCalleeName(node.expression);
    if (fnName === "renderSelectRow") {
      const arg0 = node.arguments[0];
      if (!arg0 || !ts.isObjectLiteralExpression(arg0)) return;
      for (const prop of arg0.properties) {
        if (
          ts.isPropertyAssignment(prop) &&
          ts.isIdentifier(prop.name) &&
          prop.name.text === "emptyOptionLabel" &&
          isConditionalUndefinedExpr(prop.initializer)
        ) {
          errors.push(
            `[STUDIO SELECT EMPTY OPTION] ${item.label} passes conditional undefined to emptyOptionLabel in renderSelectRow(); use includeEmptyOption instead`,
          );
        }
      }
    } else if (fnName === "renderSelectOptions") {
      const arg2 = node.arguments[2];
      if (!arg2) return;
      if (ts.isObjectLiteralExpression(arg2)) {
        for (const prop of arg2.properties) {
          if (
            ts.isPropertyAssignment(prop) &&
            ts.isIdentifier(prop.name) &&
            prop.name.text === "emptyOptionLabel" &&
            isConditionalUndefinedExpr(prop.initializer)
          ) {
            errors.push(
              `[STUDIO SELECT EMPTY OPTION] ${item.label} passes conditional undefined to emptyOptionLabel in renderSelectOptions(); use includeEmptyOption instead`,
            );
          }
        }
      } else if (isConditionalUndefinedExpr(arg2)) {
        errors.push(
          `[STUDIO SELECT EMPTY OPTION] ${item.label} passes conditional undefined as emptyOptionLabel in renderSelectOptions(); use includeEmptyOption instead`,
        );
      }
    }
  });
}

/**
 * AST check: require a `[data-dialog-live-polite]` region inside every open
 * `<dialog class="studio-dialog">` (`C3`), immune to `=>` arrows inside interpolated attributes.
 */
export function checkDialogLivePoliteRegions(item, errors) {
  const sf = parseTsSource(item);
  visitAst(sf, (node) => {
    if (!ts.isTaggedTemplateExpression(node)) return;
    if (!ts.isIdentifier(node.tag) || node.tag.text !== "html") return;
    const tpl = node.template;
    let skeleton = "";
    if (ts.isNoSubstitutionTemplateLiteral(tpl)) {
      skeleton = tpl.text;
    } else {
      skeleton = tpl.head.text;
      for (const span of tpl.templateSpans) {
        const exprTxt = span.expression.getText(sf).trim();
        const marker =
          exprTxt === "nothing"
            ? "__NOTHING__"
            : /\bdata-dialog-live-polite\b/.test(exprTxt)
              ? "data-dialog-live-polite"
              : "__EXPR__";
        skeleton += marker + span.literal.text;
      }
    }
    const re = /<dialog\b[^>]*>[\s\S]*?<\/dialog>/g;
    let m;
    while ((m = re.exec(skeleton)) !== null) {
      const block = m[0];
      const openTagEnd = block.indexOf(">");
      if (openTagEnd < 0) continue;
      const openTag = block.slice(0, openTagEnd + 1);
      if (!/\bclass\s*=\s*["'][^"']*\bstudio-dialog\b/.test(openTag)) {
        continue;
      }
      const inner = block.slice(openTagEnd + 1, block.length - "</dialog>".length).trim();
      if (inner === "__NOTHING__" || inner === "") {
        continue;
      }
      if (!/\bdata-dialog-live-polite\b/.test(inner)) {
        errors.push(
          `[STUDIO DIALOG LIVE REGION] ${item.label} renders an open <dialog class="studio-dialog"> without [data-dialog-live-polite]`,
        );
      }
    }
  });
}

function collectStringLiteralsFromNode(node, out) {
  if (!node) return;
  const direct = getStringLiteralValue(node);
  if (direct) {
    out.push(direct);
    return;
  }
  if (ts.isConditionalExpression(node)) {
    collectStringLiteralsFromNode(node.whenTrue, out);
    collectStringLiteralsFromNode(node.whenFalse, out);
  }
}

function runHandoffGuardrails(sourceEntries, allViewsText, errors) {
  for (const item of sourceEntries) {
    if (
      !item.relFromFrontend.startsWith("src/views/") &&
      !item.relFromFrontend.startsWith("src/components/")
    ) {
      continue;
    }
    const sf = parseTsSource(item);
    visitAst(sf, (node) => {
      if (!ts.isCallExpression(node)) return;
      const fnName = getCalleeName(node.expression);
      if (fnName !== "openDeviceSection" && fnName !== "openSystemSection") return;
      const arg1 = node.arguments[1];
      if (!arg1) return;
      const literals = [];
      collectStringLiteralsFromNode(arg1, literals);
      for (const cardId of literals) {
        if (
          !allViewsText.includes(`isHandoffTarget("${cardId}")`) &&
          !allViewsText.includes(`isHandoffTarget('${cardId}')`)
        ) {
          errors.push(
            `[STUDIO HANDOFF] ${item.label} jumps to "${cardId}" without a matching isHandoffTarget("${cardId}") hook in src/views/`,
          );
        }
      }
    });
  }
}

const STUDIO_CONTRACT_CONST_NAMES = new Set([
  "MAX_DOCK_ITEMS",
  "MAX_PINNED_ITEMS",
  "SHORTCUT_LABEL_MAX",
  "PINNED_PAGE_TITLE_MAX",
  "MAX_PINNED_GRID_PAGES",
  "PINNED_GRID_MAX_COLS",
  "PINNED_GRID_MAX_ROWS",
  "MAX_WALLPAPER_UPLOAD_BYTES",
  "MAX_WORLD_CLOCKS",
  "MAX_ALARM_SLOTS",
  "WAKE_WORD_CUTOFF_MIN",
  "WAKE_WORD_CUTOFF_MAX",
  "MAX_VOLUME_OVERRIDES",
  "MAX_REMOTE_GROUPS",
  "MAX_REMOTE_GROUP_REMOTES",
  "MAX_MEDIA_IMPORT_BATCH",
]);

const BARE_I18N_LIMIT_PATTERNS = [
  { label: "up to <N>", re: /\bup to\s+(?!1\b)\d+\b/i },
  { label: "maximum <N>", re: /\bmaximum\s+\d+\b/i },
  { label: "hardcoded MB cap", re: /\b(?:exceeds|over)\s+\d+\s+MB\b|\b\d+\s+MB\s+or\s+smaller\b/i },
  { label: "first <N> visible", re: /\bfirst\s+\d+\s+visible\b/i },
  { label: "hardcoded digit range", re: /\b\d+-to-\d+-digit\b|\b\d+\s+to\s+\d+\s+digits\b/i },
  { label: "hardcoded swatch count", re: /\b\d+-swatch\b/i },
  { label: "hardcoded numeric range", re: /\((?:\d+(?:\.\d+)?)\s*(?:to|–)\s*(?:\d+(?:\.\d+)?)\s*(?:seconds|;)/i },
];

function isPureNumericExpr(node) {
  if (ts.isNumericLiteral(node)) return true;
  if (
    ts.isBinaryExpression(node) &&
    node.operatorToken.kind === ts.SyntaxKind.AsteriskToken
  ) {
    return isPureNumericExpr(node.left) && isPureNumericExpr(node.right);
  }
  return false;
}

/**
 * AST check: enforce single-source contract limits across Studio TypeScript (`[STUDIO CONTRACT LIMITS]`).
 */
export function checkStudioContractLimits(sourceEntries, errors) {
  const maxLenRe = /\bmaxlength\s*=\s*["'](\d+)["']/gi;

  for (const item of sourceEntries) {
    const rel = item.relFromFrontend || item.label;
    if (rel === "src/protocol-schema.ts") continue;
    const sf = parseTsSource(item);

    visitAst(sf, (node) => {
      if (
        ts.isVariableDeclaration(node) &&
        ts.isIdentifier(node.name) &&
        STUDIO_CONTRACT_CONST_NAMES.has(node.name.text) &&
        node.initializer &&
        isPureNumericExpr(node.initializer)
      ) {
        errors.push(
          `[STUDIO CONTRACT LIMITS] ${item.label} hardcodes ${node.name.text} = ${node.initializer.getText(sf)}; derive it from PROTOCOL_LIMITS / STUDIO_LIMITS`,
        );
      }
    });

    const code = stripTsCommentsViaScanner(item.text);
    for (const m of code.matchAll(maxLenRe)) {
      if (m[1] === "7") continue; // CSS #RRGGBB hex string literal length
      errors.push(
        `[STUDIO CONTRACT LIMITS] ${item.label} uses hardcoded maxlength="${m[1]}"; bind maxlength=\${String(PROTOCOL_LIMITS.* | STUDIO_LIMITS.*)}`,
      );
    }
  }
}

/**
 * Enforce 1:1 parity between `src/i18n/en.ts`, `protocol_v1.json`, and `studio_contract.json`
 * (`[STUDIO I18N CONTRACT PARITY]`).
 */
export function checkStudioI18nContractParity(frontendDir, sourceEntries, i18nData, errors) {
  const latterDir = path.resolve(frontendDir, "..", "custom_components", "latter");
  const protoPath = path.join(latterDir, "protocol_v1.json");
  const contractPath = path.join(latterDir, "studio_contract.json");

  if (i18nData?.prefLabels && fs.existsSync(contractPath)) {
    const contract = JSON.parse(fs.readFileSync(contractPath, "utf8"));
    const prefUi = contract?.device_pref_ui || {};
    for (const [key, ui] of Object.entries(prefUi)) {
      const expected = typeof ui?.label === "string" ? ui.label : "";
      const actual = i18nData.prefLabels[key];
      if (actual !== expected) {
        errors.push(
          `[STUDIO I18N CONTRACT PARITY] PREF_LABELS.${key} (${JSON.stringify(actual)}) != studio_contract.json device_pref_ui.${key}.label (${JSON.stringify(expected)})`,
        );
      }
    }
  }

  if (i18nData?.prefOptionLabels && fs.existsSync(protoPath)) {
    const proto = JSON.parse(fs.readFileSync(protoPath, "utf8"));
    for (const spec of proto?.device_pref_specs || []) {
      for (const opt of spec?.options || []) {
        const val = i18nData.prefOptionLabels[opt];
        if (typeof val !== "string" || !val.trim()) {
          errors.push(
            `[STUDIO I18N CONTRACT PARITY] PREF_OPTION_LABELS missing wire option ${JSON.stringify(opt)} (from pref ${spec.key})`,
          );
        }
      }
    }
  }

  const enEntry = sourceEntries.find(
    (e) => (e.relFromFrontend || e.label) === "src/i18n/en.ts",
  );
  if (!enEntry) return;
  const cleanEn = stripTsCommentsViaScanner(enEntry.text);
  const startIdx = cleanEn.indexOf("export const EN_STRINGS = {");
  const endIdx = cleanEn.indexOf("} as const;", startIdx);
  if (startIdx < 0 || endIdx < 0) return;
  const body = cleanEn.slice(startIdx, endIdx);

  for (const rawLine of body.split(/\r?\n/)) {
    if (!rawLine.includes('"') && !rawLine.includes("`")) continue;
    for (const pat of BARE_I18N_LIMIT_PATTERNS) {
      const m = pat.re.exec(rawLine);
      if (m) {
        errors.push(
          `[STUDIO I18N CONTRACT PARITY] src/i18n/en.ts has hardcoded contract limit numeral (${pat.label}: ${JSON.stringify(m[0])}); interpolate PROTOCOL_LIMITS / STUDIO_LIMITS instead`,
        );
      }
    }
  }
}

/**
 * AST check: verify every `runSystemCommand` / `runDeviceCommand` targeting a `requires_rev: true`
 * command in `studio_contract.json` sends `expected_config_rev` (`[STUDIO REQUIRES_REV]`).
 */
function checkRequiresRevCoverage(frontendDir, sourceEntries, errors) {
  const contractPath = path.resolve(
    frontendDir,
    "..",
    "custom_components",
    "latter",
    "studio_contract.json",
  );
  if (!fs.existsSync(contractPath)) return;
  const contract = JSON.parse(fs.readFileSync(contractPath, "utf8"));
  const policies = contract?.studio_contract?.command_policies || {};
  const requiresRevCmds = new Set(
    Object.entries(policies)
      .filter(([, p]) => Boolean(p?.requires_rev))
      .map(([name]) => name),
  );

  for (const item of sourceEntries) {
    if (!item.relFromFrontend.startsWith("src/state/")) continue;
    const sf = parseTsSource(item);
    visitAst(sf, (node) => {
      if (!ts.isCallExpression(node)) return;
      const callee = getCalleeName(node.expression);
      if (callee !== "runSystemCommand" && callee !== "runDeviceCommand") return;
      const cmdArgIdx = callee === "runSystemCommand" ? 0 : 1;
      const payloadArgIdx = callee === "runSystemCommand" ? 1 : 2;
      const cmd = getStringLiteralValue(node.arguments[cmdArgIdx]);
      if (!cmd || !requiresRevCmds.has(cmd)) return;

      const payloadArg = node.arguments[payloadArgIdx];
      let hasExpectedRev = false;
      if (payloadArg) {
        const argText = payloadArg.getText(sf);
        if (argText.includes("expected_config_rev")) {
          hasExpectedRev = true;
        } else if (ts.isIdentifier(payloadArg)) {
          // Walk up to enclosing function/method/arrow body and verify `<payloadVar>` sets `expected_config_rev`
          let cur = node.parent;
          while (
            cur &&
            !ts.isFunctionLike(cur) &&
            !ts.isSourceFile(cur)
          ) {
            cur = cur.parent;
          }
          if (cur && cur.getText(sf).includes("expected_config_rev")) {
            hasExpectedRev = true;
          }
        }
      }
      if (!hasExpectedRev) {
        const line = sf.getLineAndCharacterOfPosition(node.getStart(sf)).line + 1;
        errors.push(
          `[STUDIO REQUIRES_REV] ${item.label}:${line} calls ${callee}("${cmd}", ...) without passing expected_config_rev`,
        );
      }
    });
  }
}

/**
 * Verify initial eager load (latter-studio.js + static chunk imports) stays within the Brotli
 * byte budget and never hoists lazy-only modules (`src/mdi-catalog.ts`) into eager chunks
 * (`[STUDIO BUNDLE BUDGET]`).
 */
function checkInitialBundleBudget(metafile, allBuiltBundles, errors) {
  const outputs = metafile?.outputs;
  if (!outputs || typeof outputs !== "object" || !Array.isArray(allBuiltBundles)) return;
  const entryKey = Object.keys(outputs).find((k) => path.basename(k) === "latter-studio.js");
  if (!entryKey) return;

  const eagerKeys = new Set([entryKey]);
  const queue = [entryKey];
  while (queue.length > 0) {
    const k = queue.shift();
    for (const imp of outputs[k]?.imports || []) {
      if (imp.kind === "import-statement" && !imp.external && !eagerKeys.has(imp.path)) {
        eagerKeys.add(imp.path);
        queue.push(imp.path);
      }
    }
  }

  const byBaseName = new Map(
    allBuiltBundles.map((b) => [path.basename(b.label), b.text]),
  );
  let totalBrotli = 0;
  for (const k of eagerKeys) {
    const base = path.basename(k);
    const text = byBaseName.get(base);
    if (typeof text === "string") {
      totalBrotli += brotliDeterministic(Buffer.from(text, "utf8")).length;
    }
    for (const inp of Object.keys(outputs[k]?.inputs || {})) {
      const norm = inp.replace(/\\/g, "/");
      if (norm === "src/mdi-catalog.ts") {
        errors.push(
          `[STUDIO BUNDLE BUDGET] Lazy-only module ${norm} was hoisted into eager chunk ${base}`,
        );
      }
    }
  }

  if (totalBrotli > MAX_EAGER_INITIAL_BROTLI_BYTES) {
    errors.push(
      `[STUDIO BUNDLE BUDGET] Initial eager Brotli download (${(totalBrotli / 1024).toFixed(1)} KB) exceeds ${(MAX_EAGER_INITIAL_BROTLI_BYTES / 1024).toFixed(1)} KB budget`,
    );
  }
}

export function runStaticGuardrails(
  frontendDir,
  metafile,
  bundleText,
  mdiBundleText,
  i18nInput = null,
  allBuiltBundles = null,
) {
  const enStrings =
    i18nInput && typeof i18nInput === "object" && "enStrings" in i18nInput
      ? i18nInput.enStrings
      : i18nInput;
  const i18nData =
    i18nInput && typeof i18nInput === "object" && "enStrings" in i18nInput
      ? i18nInput
      : { enStrings, prefLabels: null, prefOptionLabels: null };
  const errors = [];
  const srcDir = path.join(frontendDir, "src");

  runStudioDagGuardrails(metafile, errors);

  const allSourceFiles = collectTsSourceFiles(srcDir);
  const sourceEntries = allSourceFiles.map((absFile) => ({
    absFile,
    relFromFrontend: path.relative(frontendDir, absFile).replace(/\\/g, "/"),
    label: path.relative(path.resolve(frontendDir, ".."), absFile).replace(/\\/g, "/"),
    text: fs.readFileSync(absFile, "utf8"),
    ast: null,
  }));

  const bannedApiRe = new RegExp(
    "hass" +
      "Tokens|hass-" +
      "subpage|CONF_WEB_THEME|renderYamlGenerator|home-assistant[\"']?\\)?\\??\\.shadowRoot|ha-panel-lovelace|\\b(?:fe" +
      "tch|call" +
      "Api|sendBeacon)\\s*\\(|\\bnew\\s+EventSource\\s*\\(",
  );
  const bannedTermRe = /\b(household|households|fleet|fleets)\b/i;
  const bannedWindowAssignRe = new RegExp("\\bwin" + "dow\\.[A-Za-z0-9_]+\\s*=(?!=)");
  const bannedInlineHandlerRe = new RegExp(
    "\\bon" + "click\\s*=|\\bon(?:change|input|keydown|toggle)\\s*=\\s*[\"']",
  );
  const STATE_ASSIGN_ALLOWED_FILES = new Set([
    "src/state/subscription.ts",
    "src/state/settings-save-controller.ts",
    "src/state/entity-actions-controller.ts",
    "src/state/lists-ops.ts",
    "src/state/photo-ops.ts",
  ]);

  for (const item of sourceEntries) {
    if (!STATE_ASSIGN_ALLOWED_FILES.has(item.relFromFrontend)) {
      const sf = parseTsSource(item);
      visitAst(sf, (node) => {
        if (
          ts.isBinaryExpression(node) &&
          node.operatorToken.kind === ts.SyntaxKind.EqualsToken &&
          ts.isPropertyAccessExpression(node.left) &&
          node.left.name.text === "state"
        ) {
          const obj = node.left.expression;
          const objName = ts.isIdentifier(obj)
            ? obj.text
            : ts.isPropertyAccessExpression(obj)
              ? obj.name.text
              : obj.kind === ts.SyntaxKind.ThisKeyword
                ? "this"
                : "";
          if (
            objName === "store" ||
            objName === "s" ||
            objName === "ctx" ||
            objName === "this" ||
            objName.endsWith("Store")
          ) {
            errors.push(
              `[STUDIO STATE OWNER] ${item.label} mutates ${node.left.getText(sf)} directly; route payload writes through ingestPayload or an approved state controller`,
            );
          }
        }
      });
    }
    const mApi = item.text.match(bannedApiRe);
    if (mApi) errors.push(`[STUDIO INVARIANT] ${item.label} matched forbidden pattern: ${mApi[0]}`);

    const mTerm = item.text.match(bannedTermRe);
    if (mTerm) errors.push(`[STUDIO TERMINOLOGY] ${item.label} matched banned term: ${mTerm[0]}`);

    const mWin = item.text.match(bannedWindowAssignRe);
    if (mWin) {
      errors.push(`[STUDIO HANDLER BINDINGS] ${item.label} assigns global property: ${mWin[0]}`);
    }

    const mOn = item.text.match(bannedInlineHandlerRe);
    if (mOn) {
      errors.push(
        `[STUDIO HANDLER BINDINGS] ${item.label} uses inline HTML event attribute: ${mOn[0]}`,
      );
    }

    checkStudioCssTokens(item, errors);
    checkInlineStyles(item, errors);
    checkReducedMotionSmoothScroll(item, errors);

    if (
      item.relFromFrontend.startsWith("src/views/") ||
      item.relFromFrontend.startsWith("src/components/") ||
      item.relFromFrontend === "src/latter-studio.ts"
    ) {
      checkSettingsRowDescIds(item, errors);
      checkDecorativeHaIcons(item, errors);
      checkSelectEmptyOptionUsage(item, errors);
      checkDialogLivePoliteRegions(item, errors);
    }

    if (/<h[3-6][^>]*class="[^"]*card-title/.test(item.text)) {
      errors.push(
        `[STUDIO HEADINGS] ${item.label} uses <h3..h6 class="card-title">; use <h2 class="card-title">`,
      );
    }

    if (/<summary\b[^>]*>(?:(?!<\/summary>)[\s\S])*?<h[1-6]\b/.test(item.text)) {
      errors.push(
        `[STUDIO HEADINGS] ${item.label} nests a heading element inside <summary>; use <span class="card-title">`,
      );
    }

    if (
      item.relFromFrontend.startsWith("src/components/dialogs/") &&
      /\btarget\s*===\s*[A-Za-z_$][\w$.]*currentTarget\b/.test(item.text)
    ) {
      errors.push(
        `[STUDIO DIALOGS] ${item.label} uses target === currentTarget for dialog dismissal; use createDialogBackdropHandlers()`,
      );
    }

    // [STUDIO FOCUS-SAFE & GLOBAL LISTENERS]
    if (
      item.relFromFrontend.startsWith("src/views/") ||
      item.relFromFrontend.startsWith("src/components/")
    ) {
      if (
        /<(?:input[^>]*type="(?:text|search|time|number|password)"|textarea\b)[^>]*\.value=\$\{\s*live\s*\(/.test(
          item.text,
        )
      ) {
        errors.push(
          `[STUDIO FOCUS-SAFE] ${item.label} binds text/time/number input .value with live(...); use focusSafe(...)`,
        );
      }
      if (
        item.relFromFrontend !== "src/lib/lit.ts" &&
        /\bseenKeys\b/.test(item.text) &&
        /\brepeat\s*\(/.test(item.text)
      ) {
        errors.push(
          `[STUDIO REPEAT] ${item.label} duplicates seenKeys repeat() deduplication outside src/lib/lit.ts`,
        );
      }
      if (
        /\b(?:globalThis|window|document)\.addEventListener\s*\(/.test(item.text) &&
        !/\b(?:registerTransientTimer|disconnectedCallback|hostDisconnected)\b/.test(item.text)
      ) {
        errors.push(
          `[STUDIO GLOBAL LISTENERS] ${item.label} attaches a global event listener without registering disconnect cleanup`,
        );
      }
    }

    // [STUDIO I18N TOASTS] Ban hardcoded English string literals in showToast / formatWsError
    if (!item.relFromFrontend.startsWith("src/i18n/")) {
      const sf = parseTsSource(item);
      visitAst(sf, (node) => {
        if (!ts.isCallExpression(node)) return;
        const callee = getCalleeName(node.expression);
        if (callee === "showToast" && getStringLiteralValue(node.arguments[0]) !== null) {
          errors.push(
            `[STUDIO I18N TOASTS] ${item.label} passes a raw string literal to showToast(); use store.t(...)`,
          );
        } else if (
          callee === "formatWsError" &&
          getStringLiteralValue(node.arguments[1]) !== null
        ) {
          errors.push(
            `[STUDIO I18N TOASTS] ${item.label} passes a raw string literal fallback to formatWsError(); use store.t(...)`,
          );
        }
      });
    }
  }

  // [STUDIO MODAL ERRORS] Dynamically discovered <dialog> files under src/components/dialogs/ + confirm-dialog.ts must render modalError / errorMessage
  const modalEntries = sourceEntries.filter(
    (e) =>
      (e.relFromFrontend === "src/components/controls/confirm-dialog.ts" ||
        e.relFromFrontend.startsWith("src/components/dialogs/")) &&
      /<dialog\b/.test(e.text),
  );
  if (modalEntries.length === 0) {
    errors.push("[STUDIO MODAL ERRORS] Dynamic dialog discovery found 0 <dialog> files");
  }
  for (const entry of modalEntries) {
    if (!/\b(?:modalError|errorMessage)\b/.test(entry.text)) {
      errors.push(
        `[STUDIO MODAL ERRORS] ${entry.label} omits modalError/errorMessage rendering (errors would be swallowed while modal is open)`,
      );
    }
  }

  // Minified-safe runtime checks across ALL built bundles (entry + lazy chunks + MDI)
  const bannedRuntimeRe = new RegExp(
    "hass" + "Tokens|hass-" + "subpage|\\bfe" + "tch\\s*\\(|\\bsendBeacon\\s*\\(|\\bnew\\s+EventSource\\s*\\(",
  );
  const builtList =
    allBuiltBundles && allBuiltBundles.length > 0
      ? allBuiltBundles
      : [
          { label: "custom_components/latter/frontend/latter-studio.js", text: bundleText },
          { label: "custom_components/latter/frontend/latter-studio-mdi.js", text: mdiBundleText },
        ];
  for (const built of builtList) {
    const mRuntime = built.text.match(bannedRuntimeRe);
    if (mRuntime) {
      errors.push(`[STUDIO BUNDLE] ${built.label} matched forbidden runtime pattern: ${mRuntime[0]}`);
    }
    const mWin = built.text.match(bannedWindowAssignRe);
    if (mWin) {
      errors.push(`[STUDIO BUNDLE] ${built.label} assigns global property: ${mWin[0]}`);
    }
  }

  // Shell & default navigation checks against canonical source
  const shellText =
    sourceEntries.find((e) => e.relFromFrontend === "src/latter-studio.ts")?.text ?? "";
  const storeText =
    sourceEntries.find((e) => e.relFromFrontend === "src/state/store.ts")?.text ?? "";
  const groupOverlayText =
    sourceEntries.find((e) => e.relFromFrontend === "src/state/group-overlay.ts")?.text ?? "";
  const rowsControlText =
    sourceEntries.find((e) => e.relFromFrontend === "src/components/controls/rows.ts")?.text ?? "";

  if (groupOverlayText.includes('entity_id.startsWith("media_player.")')) {
    errors.push(
      '[STUDIO OVERLAYS] src/state/group-overlay.ts must not scan esphome.sections for media_player.* volume_step_size (use top-level payload.speaker_volume)',
    );
  }
  if (!rowsControlText.includes("aria-valuetext=${live(")) {
    errors.push(
      "[STUDIO CONTROLS] src/components/controls/rows.ts must bind range aria-valuetext with live(...) so Lit reconciles imperative updates",
    );
  }

  const tabDevPos = shellText.indexOf('id="tab-scope-device"');
  const tabSysPos = shellText.indexOf('id="tab-scope-system"');
  if (!(tabDevPos >= 0 && tabSysPos > tabDevPos)) {
    errors.push("[STUDIO DEFAULT VIEW] tab-scope-device must appear before tab-scope-system");
  }
  if (!/currentScope(?:\s*:\s*[^=]+)?\s*=\s*"device"/.test(storeText)) {
    errors.push('[STUDIO DEFAULT VIEW] Default scope must initialize to "device"');
  }
  if (!/currentViewId(?:\s*:\s*[^=]+)?\s*=\s*"select_device_prompt"/.test(storeText)) {
    errors.push('[STUDIO DEFAULT VIEW] Default view must initialize to "select_device_prompt"');
  }
  if (!/(?:_applyRoute|applyRoute)\s*\(/.test(shellText)) {
    errors.push("[STUDIO DEFAULT VIEW] Shell must invoke _applyRoute / applyRoute");
  }

  // D-014 two-column layout verification across all 13 two-column views in canonical source
  const allViewsText = sourceEntries
    .filter((e) => e.relFromFrontend.startsWith("src/views/"))
    .map((e) => e.text)
    .join("\n");

  const twoColumnViews = [
    "system_overview",
    "shared_entities",
    "remotes",
    "system_sync",
    "area_tracking",
    "system_tools",
    "dashboard",
    "display",
    "interface",
    "audio_voice",
    "power",
    "presence",
    "system",
  ];
  for (const vid of twoColumnViews) {
    const secRe = new RegExp(`<section id="view-${vid}"[\\s\\S]*?<\\/section>`);
    const secMatch = allViewsText.match(secRe);
    if (!secMatch) {
      errors.push(`[STUDIO LAYOUT] Missing <section id="view-${vid}">`);
      continue;
    }
    const colsCnt = (secMatch[0].match(/<div class="columns">/g) || []).length;
    const colCnt = (secMatch[0].match(/<div class="column">/g) || []).length;
    if (colsCnt !== 1 || colCnt !== 2) {
      errors.push(
        `[STUDIO LAYOUT] D-014 violation in view-${vid}: expected 1 .columns and 2 .column, found ${colsCnt} .columns and ${colCnt} .column`,
      );
    }
  }

  runHandoffGuardrails(sourceEntries, allViewsText, errors);
  runForcedColorsOrderGuardrail(sourceEntries, errors);
  checkStudioContractLimits(sourceEntries, errors);
  checkStudioI18nContractParity(frontendDir, sourceEntries, i18nData, errors);
  runI18nGuardrails(sourceEntries, enStrings, errors);
  checkRequiresRevCoverage(frontendDir, sourceEntries, errors);
  checkInitialBundleBudget(metafile, builtList, errors);

  if (errors.length > 0) {
    for (const e of errors) {
      process.stderr.write(`  - ${e}\n`);
    }
    throw new Error(`Studio guardrail verification failed with ${errors.length} issue(s)`);
  }
}
