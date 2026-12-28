/**
 * Studio Static Guardrails & Coarse Directory DAG Validator (Tarjan SCC over esbuild metafile, `D-078`).
 */

import fs from "node:fs";
import path from "node:path";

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

function skipWsAndComments(src, idx) {
  const n = src.length;
  let i = idx;
  while (i < n) {
    const ch = src[i];
    if (ch === " " || ch === "\t" || ch === "\n" || ch === "\r") {
      i += 1;
      continue;
    }
    if (ch === "/" && src[i + 1] === "/") {
      const nl = src.indexOf("\n", i + 2);
      i = nl < 0 ? n : nl + 1;
      continue;
    }
    if (ch === "/" && src[i + 1] === "*") {
      const end = src.indexOf("*/", i + 2);
      i = end < 0 ? n : end + 2;
      continue;
    }
    break;
  }
  return i;
}

function readJsStringLiteral(src, idx) {
  const quote = src[idx];
  if (quote !== '"' && quote !== "'") return null;
  const n = src.length;
  let i = idx + 1;
  let val = "";
  while (i < n) {
    const ch = src[i];
    if (ch === "\\" && i + 1 < n) {
      val += src[i + 1];
      i += 2;
      continue;
    }
    if (ch === quote) {
      return { value: val, nextIdx: i + 1 };
    }
    val += ch;
    i += 1;
  }
  return null;
}

function scanObjectLiteralKeys(src, openBraceIdx) {
  const n = src.length;
  let i = openBraceIdx + 1;
  const keys = new Set();
  let expectKey = true;
  let braceDepth = 0;
  let parenDepth = 0;
  let bracketDepth = 0;

  while (i < n) {
    i = skipWsAndComments(src, i);
    if (i >= n) break;
    const ch = src[i];

    if (braceDepth === 0 && parenDepth === 0 && bracketDepth === 0) {
      if (ch === "}") {
        return { keys, hasSpread: false, nextIdx: i + 1 };
      }
      if (ch === ",") {
        expectKey = true;
        i += 1;
        continue;
      }
      if (expectKey) {
        if (src.startsWith("...", i)) {
          return { keys, hasSpread: true, nextIdx: i + 3 };
        }
        if (ch === '"' || ch === "'") {
          const lit = readJsStringLiteral(src, i);
          if (lit) {
            keys.add(lit.value);
            i = lit.nextIdx;
            expectKey = false;
            continue;
          }
        }
        if (/[A-Za-z_$]/.test(ch)) {
          let j = i + 1;
          while (j < n && /[A-Za-z0-9_$]/.test(src[j])) j += 1;
          const ident = src.slice(i, j);
          const after = skipWsAndComments(src, j);
          if (src[after] === ":" || src[after] === "," || src[after] === "}") {
            keys.add(ident);
            i = j;
            expectKey = false;
            continue;
          }
        }
      }
    }

    if (ch === '"' || ch === "'") {
      const lit = readJsStringLiteral(src, i);
      i = lit ? lit.nextIdx : i + 1;
      continue;
    }
    if (ch === "`") {
      i += 1;
      while (i < n) {
        if (src[i] === "\\") {
          i += 2;
          continue;
        }
        if (src[i] === "`") {
          i += 1;
          break;
        }
        i += 1;
      }
      continue;
    }
    if (ch === "{") braceDepth += 1;
    else if (ch === "}") braceDepth = Math.max(0, braceDepth - 1);
    else if (ch === "(") parenDepth += 1;
    else if (ch === ")") parenDepth = Math.max(0, parenDepth - 1);
    else if (ch === "[") bracketDepth += 1;
    else if (ch === "]") bracketDepth = Math.max(0, bracketDepth - 1);
    i += 1;
  }
  return { keys, hasSpread: false, nextIdx: i };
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

  // (b) Static t("key", { ... }) placeholder parity check
  const placeholdersByKey = new Map();
  for (const [key, tmpl] of Object.entries(enStrings)) {
    if (typeof tmpl !== "string") continue;
    const names = [...new Set([...tmpl.matchAll(/\{([a-zA-Z0-9_]+)\}/g)].map((m) => m[1]))];
    if (names.length > 0) {
      placeholdersByKey.set(key, names);
    }
  }

  const callRe = /(?:^|[^A-Za-z0-9_$])(?:(?:store|this|ctx|opts)\.)?t\s*\(/g;
  for (const item of nonCatalogEntries) {
    callRe.lastIndex = 0;
    let m;
    while ((m = callRe.exec(item.text)) !== null) {
      const argStart = skipWsAndComments(item.text, m.index + m[0].length);
      const keyLit = readJsStringLiteral(item.text, argStart);
      if (!keyLit) continue;
      const required = placeholdersByKey.get(keyLit.value);
      if (!required) continue;

      const afterKey = skipWsAndComments(item.text, keyLit.nextIdx);
      const nextCh = item.text[afterKey];
      if (nextCh === ")") {
        errors.push(
          `[STUDIO I18N PLACEHOLDERS] ${item.label} calls t("${keyLit.value}") without required placeholder(s): ${required.join(", ")}`,
        );
        continue;
      }
      if (nextCh !== ",") continue;

      const paramStart = skipWsAndComments(item.text, afterKey + 1);
      if (
        item.text.startsWith("undefined", paramStart) ||
        item.text.startsWith("null", paramStart)
      ) {
        errors.push(
          `[STUDIO I18N PLACEHOLDERS] ${item.label} calls t("${keyLit.value}", ${item.text.startsWith("undefined", paramStart) ? "undefined" : "null"}) without required placeholder(s): ${required.join(", ")}`,
        );
        continue;
      }
      if (item.text[paramStart] !== "{") {
        continue;
      }
      const scanned = scanObjectLiteralKeys(item.text, paramStart);
      if (scanned.hasSpread) continue;
      const missing = required.filter((name) => !scanned.keys.has(name));
      if (missing.length > 0) {
        errors.push(
          `[STUDIO I18N PLACEHOLDERS] ${item.label} calls t("${keyLit.value}", {...}) missing placeholder(s): ${missing.join(", ")}`,
        );
      }
    }
  }
}

function runForcedColorsOrderGuardrail(sourceEntries, errors) {
  const tokensEntry = sourceEntries.find((e) => e.relFromFrontend === "src/styles/tokens.ts");
  if (!tokensEntry) {
    errors.push("[STUDIO FORCED-COLORS] Missing src/styles/tokens.ts");
    return;
  }
  const stylesMatch = tokensEntry.text.match(
    /export\s+const\s+STUDIO_STYLES\s*=\s*css`([\s\S]*?)`/,
  );
  if (!stylesMatch) {
    errors.push("[STUDIO FORCED-COLORS] Could not locate STUDIO_STYLES in src/styles/tokens.ts");
    return;
  }
  const body = stylesMatch[1];
  const dialogPos = body.indexOf("${DIALOG_STYLES}");
  const forcedPos = body.indexOf("${FORCED_COLORS_STYLES}");
  if (dialogPos < 0 || forcedPos < 0 || forcedPos <= dialogPos) {
    errors.push(
      "[STUDIO FORCED-COLORS] src/styles/tokens.ts must place ${FORCED_COLORS_STYLES} after ${DIALOG_STYLES} in STUDIO_STYLES",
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

const ALLOWED_TOKEN_STYLE_HELPERS = new Set(["shortcutAccentStyle"]);

export const BANNED_INLINE_STYLE_RE =
  /\bstyle\s*=\s*["'](?!\s*--|\s*\$\{)|\bstyle\s*=\s*["']\s*\$\{\s*["'`](?!\s*--)|\bstyle\s*=\s*\$\{\s*["'`](?!\s*--)|\.style\.(?!setProperty\(["']--)|\bstyle\.cssText\b/;

function readBalancedBraces(src, openBraceIdx) {
  const n = src.length;
  let depth = 1;
  let i = openBraceIdx + 1;
  while (i < n && depth > 0) {
    const ch = src[i];
    if (ch === '"' || ch === "'") {
      const lit = readJsStringLiteral(src, i);
      i = lit ? lit.nextIdx : i + 1;
      continue;
    }
    if (ch === "`") {
      i += 1;
      while (i < n) {
        if (src[i] === "\\") {
          i += 2;
          continue;
        }
        if (src[i] === "$" && src[i + 1] === "{") {
          i = readBalancedBraces(src, i + 1).nextIdx;
          continue;
        }
        if (src[i] === "`") {
          i += 1;
          break;
        }
        i += 1;
      }
      continue;
    }
    if (ch === "{") depth += 1;
    else if (ch === "}") depth -= 1;
    i += 1;
  }
  return { inner: src.slice(openBraceIdx + 1, i - 1), nextIdx: i };
}

function readBalancedTemplateLiteral(src, openBacktickIdx) {
  const n = src.length;
  if (src[openBacktickIdx] !== "`") return null;
  let i = openBacktickIdx + 1;
  while (i < n) {
    const ch = src[i];
    if (ch === "\\") {
      i += 2;
      continue;
    }
    if (ch === "$" && src[i + 1] === "{") {
      const { nextIdx } = readBalancedBraces(src, i + 1);
      i = nextIdx;
      continue;
    }
    if (ch === "`") {
      return { value: src.slice(openBacktickIdx + 1, i), nextIdx: i + 1 };
    }
    i += 1;
  }
  return null;
}

function readBalancedParensEnd(src, openParenIdx) {
  const n = src.length;
  if (src[openParenIdx] !== "(") return -1;
  let depth = 1;
  let i = openParenIdx + 1;
  while (i < n && depth > 0) {
    const ch = src[i];
    if (ch === '"' || ch === "'") {
      const lit = readJsStringLiteral(src, i);
      i = lit ? lit.nextIdx : i + 1;
      continue;
    }
    if (ch === "`") {
      const tpl = readBalancedTemplateLiteral(src, i);
      i = tpl ? tpl.nextIdx : i + 1;
      continue;
    }
    if (ch === "(") depth += 1;
    else if (ch === ")") depth -= 1;
    i += 1;
  }
  return depth === 0 ? i : -1;
}

function splitStyleDeclarations(cssBody, allowTemplateExprs) {
  const n = cssBody.length;
  const segments = [];
  let cur = "";
  let i = 0;
  while (i < n) {
    if (allowTemplateExprs && cssBody[i] === "$" && cssBody[i + 1] === "{") {
      const { inner, nextIdx } = readBalancedBraces(cssBody, i + 1);
      cur += `\${${inner}}`;
      i = nextIdx;
      continue;
    }
    if (cssBody[i] === ";") {
      const trimmed = cur.trim();
      if (trimmed) segments.push(trimmed);
      cur = "";
      i += 1;
      continue;
    }
    cur += cssBody[i];
    i += 1;
  }
  const tail = cur.trim();
  if (tail) segments.push(tail);
  return segments;
}

function isWholeTemplateExprSegment(seg) {
  if (!seg.startsWith("${") || !seg.endsWith("}")) return false;
  return readBalancedBraces(seg, 1).nextIdx === seg.length;
}

export function isValidTokenStyleCssString(
  cssBody,
  allowTemplateExprs = false,
  sourceText = "",
  visitedIdents = new Set(),
) {
  const segments = splitStyleDeclarations(cssBody, allowTemplateExprs);
  for (const seg of segments) {
    if (allowTemplateExprs && isWholeTemplateExprSegment(seg)) {
      if (!isAllowedTokenStyleExpr(seg.slice(2, -1), sourceText, visitedIdents)) {
        return false;
      }
      continue;
    }
    if (!/^--[A-Za-z0-9_-]+\s*:/.test(seg)) {
      return false;
    }
  }
  return true;
}

function readAssignmentRhs(src, rhsStartIdx) {
  const n = src.length;
  let i = skipWsAndComments(src, rhsStartIdx);
  if (i >= n) return null;
  if (src[i] === '"' || src[i] === "'") {
    const lit = readJsStringLiteral(src, i);
    if (!lit) return null;
    const after = skipWsAndComments(src, lit.nextIdx);
    const ch = src[after];
    if (after < n && ch !== ";" && ch !== "," && ch !== ")" && ch !== "}") {
      return null;
    }
    return { expr: src.slice(i, lit.nextIdx) };
  }
  if (src[i] === "`") {
    const tpl = readBalancedTemplateLiteral(src, i);
    if (!tpl) return null;
    const after = skipWsAndComments(src, tpl.nextIdx);
    const ch = src[after];
    if (after < n && ch !== ";" && ch !== "," && ch !== ")" && ch !== "}") {
      return null;
    }
    return { expr: src.slice(i, tpl.nextIdx) };
  }
  const start = i;
  let parenDepth = 0;
  let braceDepth = 0;
  let bracketDepth = 0;
  while (i < n) {
    const ch = src[i];
    if (ch === '"' || ch === "'") {
      const lit = readJsStringLiteral(src, i);
      i = lit ? lit.nextIdx : i + 1;
      continue;
    }
    if (ch === "`") {
      const tpl = readBalancedTemplateLiteral(src, i);
      i = tpl ? tpl.nextIdx : i + 1;
      continue;
    }
    if (
      parenDepth === 0 &&
      braceDepth === 0 &&
      bracketDepth === 0 &&
      (ch === ";" || ch === "\n" || ch === "\r" || ch === "," || ch === ")")
    ) {
      break;
    }
    if (ch === "(") parenDepth += 1;
    else if (ch === ")") parenDepth = Math.max(0, parenDepth - 1);
    else if (ch === "{") braceDepth += 1;
    else if (ch === "}") braceDepth = Math.max(0, braceDepth - 1);
    else if (ch === "[") bracketDepth += 1;
    else if (ch === "]") bracketDepth = Math.max(0, bracketDepth - 1);
    i += 1;
  }
  const expr = src.slice(start, i).trim();
  return expr ? { expr } : null;
}

function isAllowedTokenStyleExpr(rawExpr, sourceText, visitedIdents = new Set()) {
  let expr = rawExpr.trim();
  const orNothing = expr.match(/^([\s\S]+?)\s*\|\|\s*nothing$/);
  if (orNothing) {
    expr = orNothing[1].trim();
  }
  if (expr === "nothing") return true;
  if (expr.startsWith('"') || expr.startsWith("'")) {
    const lit = readJsStringLiteral(expr, 0);
    if (!lit || lit.nextIdx !== expr.length) return false;
    return isValidTokenStyleCssString(lit.value, false, sourceText, visitedIdents);
  }
  if (expr.startsWith("`")) {
    const tpl = readBalancedTemplateLiteral(expr, 0);
    if (!tpl || tpl.nextIdx !== expr.length) return false;
    return isValidTokenStyleCssString(tpl.value, true, sourceText, visitedIdents);
  }
  if (/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(expr)) {
    if (visitedIdents.has(expr)) return false;
    const nextVisited = new Set(visitedIdents);
    nextVisited.add(expr);
    const assignRe = new RegExp(`\\b${expr}\\s*=(?![=>])`, "g");
    let found = 0;
    let m;
    while ((m = assignRe.exec(sourceText)) !== null) {
      found += 1;
      const rhs = readAssignmentRhs(sourceText, m.index + m[0].length);
      if (!rhs || !isAllowedTokenStyleExpr(rhs.expr, sourceText, nextVisited)) {
        return false;
      }
    }
    return found > 0;
  }
  const callMatch = expr.match(/^([A-Za-z_$][A-Za-z0-9_$]*)\s*\(/);
  if (callMatch) {
    const openParenIdx = expr.indexOf("(");
    if (readBalancedParensEnd(expr, openParenIdx) !== expr.length) {
      return false;
    }
    return ALLOWED_TOKEN_STYLE_HELPERS.has(callMatch[1]);
  }
  return false;
}

export function checkInlineStyles(
  item,
  errors,
  bannedInlineStyleRe = BANNED_INLINE_STYLE_RE,
) {
  const text = item.text;
  const mStyle = text.match(bannedInlineStyleRe);
  if (mStyle) {
    errors.push(`[STUDIO INLINE STYLES] ${item.label} uses non-token inline style: ${mStyle[0]}`);
  }

  for (const mExpr of text.matchAll(/\bstyle\s*=\s*\$\{/g)) {
    const openBraceIdx = mExpr.index + mExpr[0].length - 1;
    const { inner } = readBalancedBraces(text, openBraceIdx);
    if (!isAllowedTokenStyleExpr(inner, text)) {
      errors.push(
        `[STUDIO INLINE STYLES] ${item.label} binds style=\${${inner.trim()}} without a verified \`--*\` custom property string or allowlisted helper`,
      );
    }
  }

  for (const mAttr of text.matchAll(/\bstyle\s*=\s*(["'])/g)) {
    const quote = mAttr[1];
    let i = mAttr.index + mAttr[0].length;
    const n = text.length;
    let attrBody = "";
    while (i < n && text[i] !== quote) {
      if (text[i] === "$" && text[i + 1] === "{") {
        const { inner, nextIdx } = readBalancedBraces(text, i + 1);
        attrBody += `\${${inner}}`;
        i = nextIdx;
        continue;
      }
      attrBody += text[i];
      i += 1;
    }

    for (const seg of splitStyleDeclarations(attrBody, true)) {
      if (isWholeTemplateExprSegment(seg)) {
        const inner = seg.slice(2, -1);
        if (!isAllowedTokenStyleExpr(inner, text)) {
          errors.push(
            `[STUDIO INLINE STYLES] ${item.label} interpolates unverified \${${inner.trim()}} inside style="..."`,
          );
        }
        continue;
      }
      if (!/^--[A-Za-z0-9_-]+\s*:/.test(seg)) {
        errors.push(
          `[STUDIO INLINE STYLES] ${item.label} uses non-token property inside style="...": ${seg}`,
        );
      }
    }
  }
}

function splitCallArgs(src, openParenIdx) {
  const n = src.length;
  let i = openParenIdx + 1;
  let parenDepth = 1;
  let braceDepth = 0;
  let bracketDepth = 0;
  let argStart = i;
  const args = [];
  while (i < n && parenDepth > 0) {
    const ch = src[i];
    if (ch === '"' || ch === "'") {
      const lit = readJsStringLiteral(src, i);
      i = lit ? lit.nextIdx : i + 1;
      continue;
    }
    if (ch === "`") {
      i += 1;
      while (i < n) {
        if (src[i] === "\\") {
          i += 2;
          continue;
        }
        if (src[i] === "`") {
          i += 1;
          break;
        }
        i += 1;
      }
      continue;
    }
    if (ch === "(") parenDepth += 1;
    else if (ch === ")") {
      parenDepth -= 1;
      if (parenDepth === 0) {
        args.push(src.slice(argStart, i));
        break;
      }
    } else if (ch === "{") braceDepth += 1;
    else if (ch === "}") braceDepth = Math.max(0, braceDepth - 1);
    else if (ch === "[") bracketDepth += 1;
    else if (ch === "]") bracketDepth = Math.max(0, bracketDepth - 1);
    else if (ch === "," && parenDepth === 1 && braceDepth === 0 && bracketDepth === 0) {
      args.push(src.slice(argStart, i));
      argStart = i + 1;
    }
    i += 1;
  }
  return args;
}

function stripJsComments(src) {
  const n = src.length;
  let i = 0;
  let out = "";
  while (i < n) {
    const ch = src[i];
    if (ch === '"' || ch === "'") {
      const lit = readJsStringLiteral(src, i);
      if (lit) {
        out += src.slice(i, lit.nextIdx);
        i = lit.nextIdx;
        continue;
      }
    }
    if (ch === "`") {
      const tpl = readBalancedTemplateLiteral(src, i);
      if (tpl) {
        out += src.slice(i, tpl.nextIdx);
        i = tpl.nextIdx;
        continue;
      }
    }
    if (ch === "/" && src[i + 1] === "/") {
      const nl = src.indexOf("\n", i + 2);
      i = nl < 0 ? n : nl;
      continue;
    }
    if (ch === "/" && src[i + 1] === "*") {
      const end = src.indexOf("*/", i + 2);
      i = end < 0 ? n : end + 2;
      continue;
    }
    out += ch;
    i += 1;
  }
  return out;
}

function extractMethodBody(src, headerRe) {
  const m = headerRe.exec(src);
  if (!m) return null;
  let braceIdx = m.index + m[0].length - 1;
  if (src[braceIdx] !== "{") {
    const openParen = src.indexOf("(", m.index);
    if (openParen < 0) return null;
    const afterParen = readBalancedParensEnd(src, openParen);
    if (afterParen < 0) return null;
    braceIdx = src.indexOf("{", afterParen);
    if (braceIdx < 0) return null;
  }
  return readBalancedBraces(src, braceIdx).inner;
}

/**
 * (a) Forbid duplicate `cfg-*` IDs shared between `src/views/` and `src/components/dialogs/` (`C4`),
 * and forbid `renderPrefControlRow` inside `src/components/dialogs/` without explicit `idPrefix`.
 */
export function checkDuplicateCfgIds(sourceEntries, errors) {
  const viewIds = new Map();
  const dialogIds = new Map();

  const recordId = (map, id, label) => {
    let set = map.get(id);
    if (!set) {
      set = new Set();
      map.set(id, set);
    }
    set.add(label);
  };

  for (const item of sourceEntries) {
    const rel = item.relFromFrontend || item.label;
    const isView = rel.startsWith("src/views/");
    const isDialog = rel.startsWith("src/components/dialogs/");
    if (!isView && !isDialog) continue;

    const code = stripJsComments(item.text);
    const targetMap = isView ? viewIds : dialogIds;

    for (const m of code.matchAll(/["'`](cfg-[a-zA-Z0-9_-]+)["'`]/g)) {
      recordId(targetMap, m[1], item.label);
    }

    if (isView) {
      for (const m of code.matchAll(/\bgetPref\s*\(\s*["']([a-zA-Z0-9_-]+)["']\s*\)/g)) {
        recordId(viewIds, `cfg-${m[1]}`, item.label);
      }
      for (const m of code.matchAll(/\bgetPrefs\s*\(\s*\[([\s\S]*?)\]\s*\)/g)) {
        for (const km of m[1].matchAll(/["']([a-zA-Z0-9_-]+)["']/g)) {
          recordId(viewIds, `cfg-${km[1]}`, item.label);
        }
      }
    }

    if (isDialog) {
      const prefRowRe = /\brenderPrefControlRow\s*\(/g;
      let pm;
      while ((pm = prefRowRe.exec(code)) !== null) {
        const openParenIdx = pm.index + pm[0].length - 1;
        const args = splitCallArgs(code, openParenIdx);
        const third = args[2] || "";
        if (!/\bidPrefix\s*:/.test(third)) {
          errors.push(
            `[STUDIO DUPLICATE IDS] ${item.label} calls renderPrefControlRow() inside src/components/dialogs/ without idPrefix (would emit duplicate cfg-* IDs)`,
          );
        }
      }
    }
  }

  for (const [id, dFiles] of dialogIds.entries()) {
    const vFiles = viewIds.get(id);
    if (vFiles && vFiles.size > 0) {
      errors.push(
        `[STUDIO DUPLICATE IDS] "${id}" is shared between src/views/ (${[...vFiles].sort().join(", ")}) and src/components/dialogs/ (${[...dFiles].sort().join(", ")}); prefix dialog control IDs with "cfg-modal-"`,
      );
    }
  }
}

/**
 * (b) Require `descId`, `id`, `forId`, or `scopeKey` when `renderSettingsRow` receives both
 * `labelHtml` and `description` (`C4`).
 */
export function checkSettingsRowDescIds(item, errors) {
  const code = stripJsComments(item.text);
  const re = /\brenderSettingsRow\s*\(/g;
  let m;
  while ((m = re.exec(code)) !== null) {
    const prevSlice = code.slice(Math.max(0, m.index - 16), m.index);
    if (/\bfunction\s+$/.test(prevSlice)) continue;
    const openParenIdx = m.index + m[0].length - 1;
    const argStart = skipWsAndComments(code, openParenIdx + 1);
    if (code[argStart] !== "{") continue;
    const scanned = scanObjectLiteralKeys(code, argStart);
    if (scanned.hasSpread) continue;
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
  }
}

/**
 * (c) Require `aria-hidden="true"` on decorative `<ha-icon>` elements (`L6`).
 */
export function checkDecorativeHaIcons(item, errors) {
  const code = stripJsComments(item.text);
  const re = /<ha-icon(?:\s|>|\/)/g;
  let m;
  while ((m = re.exec(code)) !== null) {
    let i = m.index + "<ha-icon".length;
    const n = code.length;
    while (i < n) {
      const ch = code[i];
      if (ch === '"' || ch === "'") {
        const lit = readJsStringLiteral(code, i);
        i = lit ? lit.nextIdx : i + 1;
        continue;
      }
      if (ch === "$" && code[i + 1] === "{") {
        i = readBalancedBraces(code, i + 1).nextIdx;
        continue;
      }
      if (ch === ">") {
        i += 1;
        break;
      }
      i += 1;
    }
    const openTag = code.slice(m.index, i);
    const hasAriaHidden = /\baria-hidden\s*=\s*["']true["']/.test(openTag);
    const hasAccessibleName =
      /\baria-label\s*=/.test(openTag) || /\baria-labelledby\s*=/.test(openTag);
    if (!hasAriaHidden && !hasAccessibleName) {
      errors.push(
        `[STUDIO HA-ICON A11Y] ${item.label} renders decorative <ha-icon> without aria-hidden="true": ${openTag.replace(/\s+/g, " ").trim()}`,
      );
    }
  }
}

/**
 * (d) Forbid unguarded `behavior: "smooth"` or CSS `scroll-behavior: smooth` (`M14`).
 */
export function checkReducedMotionSmoothScroll(item, errors) {
  const code = stripJsComments(item.text);
  const checksReducedMotion =
    /\bprefersReducedMotion\s*\(/.test(code) || /prefers-reduced-motion/.test(code);

  if (/\bbehavior\s*:\s*["']smooth["']/.test(code)) {
    errors.push(
      `[STUDIO REDUCED MOTION] ${item.label} uses unguarded behavior: "smooth"; gate with prefersReducedMotion()`,
    );
  } else if (/\bbehavior\s*:[^,;\n}]*["']smooth["']/.test(code) && !checksReducedMotion) {
    errors.push(
      `[STUDIO REDUCED MOTION] ${item.label} uses smooth scroll behavior without checking prefersReducedMotion()`,
    );
  }

  if (/\bscroll-behavior\s*:\s*smooth\b/.test(code) && !/prefers-reduced-motion/.test(code)) {
    errors.push(
      `[STUDIO REDUCED MOTION] ${item.label} uses unguarded scroll-behavior: smooth without prefers-reduced-motion`,
    );
  }
}

/**
 * (e) Require every modal checked in `StudioStore.hasOpenModal` to be explicitly accounted for
 * in both `onActiveDeviceChangedOp` and `hostDisconnected()` (`C1`).
 */
export function checkModalLifecycleParity(storeText, routingText, errors) {
  const cleanStore = stripJsComments(storeText || "");
  const cleanRouting = stripJsComments(routingText || "");

  const hasOpenBody = extractMethodBody(cleanStore, /\bget\s+hasOpenModal\s*\(\s*\)[^{]*\{/);
  if (!hasOpenBody) {
    errors.push("[STUDIO MODAL LIFECYCLE] Could not locate StudioStore.hasOpenModal in src/state/store.ts");
    return;
  }

  const modals = [...new Set([...hasOpenBody.matchAll(/\bthis\.([A-Za-z0-9_]+)\.open\b/g)].map((m) => m[1]))];
  if (modals.length === 0) {
    errors.push("[STUDIO MODAL LIFECYCLE] StudioStore.hasOpenModal referenced 0 modal .open flags");
    return;
  }

  const hostDiscBody = extractMethodBody(cleanStore, /\bhostDisconnected\s*\(\s*\)[^{]*\{/);
  if (!hostDiscBody) {
    errors.push("[STUDIO MODAL LIFECYCLE] Could not locate StudioStore.hostDisconnected() in src/state/store.ts");
  }

  const deviceChangedBody = extractMethodBody(
    cleanRouting,
    /\bfunction\s+onActiveDeviceChangedOp\s*\(/,
  );
  if (!deviceChangedBody) {
    errors.push(
      "[STUDIO MODAL LIFECYCLE] Could not locate onActiveDeviceChangedOp() in src/state/routing.ts",
    );
  }
  const routeCleanupBody =
    deviceChangedBody && /\bclearTransientRouteState\s*\(/.test(deviceChangedBody)
      ? extractMethodBody(cleanRouting, /\bfunction\s+clearTransientRouteState\s*\(/) || ""
      : "";
  const effectiveDeviceChangeBody = `${deviceChangedBody || ""}\n${routeCleanupBody}`;

  for (const modal of modals) {
    if (hostDiscBody && !new RegExp(`\\bthis\\.${modal}\\s*=(?!=)`).test(hostDiscBody)) {
      errors.push(
        `[STUDIO MODAL LIFECYCLE] Modal "${modal}" in StudioStore.hasOpenModal is not reset in hostDisconnected()`,
      );
    }
    if (
      deviceChangedBody &&
      !new RegExp(`\\bstore\\.${modal}\\s*=(?!=)`).test(effectiveDeviceChangeBody)
    ) {
      errors.push(
        `[STUDIO MODAL LIFECYCLE] Modal "${modal}" in StudioStore.hasOpenModal is not accounted for in onActiveDeviceChangedOp()`,
      );
    }
  }
}

/**
 * (f) Forbid conditional `undefined` in `emptyOptionLabel` on `renderSelectRow` / `renderSelectOptions`
 * (enforce explicit `includeEmptyOption`, `H9`).
 */
export function checkSelectEmptyOptionUsage(item, errors) {
  const code = stripJsComments(item.text);
  const callRe = /\b(renderSelectRow|renderSelectOptions)\s*\(/g;
  let m;
  while ((m = callRe.exec(code)) !== null) {
    const fnName = m[1];
    const prevSlice = code.slice(Math.max(0, m.index - 16), m.index);
    if (/\bfunction\s+$/.test(prevSlice)) continue;
    const openParenIdx = m.index + m[0].length - 1;
    const args = splitCallArgs(code, openParenIdx);

    if (fnName === "renderSelectRow") {
      const optsArg = args[0] || "";
      if (/\bemptyOptionLabel\s*:\s*[^,}]*(?:\?\s*undefined\b|:\s*undefined\b)/.test(optsArg)) {
        errors.push(
          `[STUDIO SELECT EMPTY OPTION] ${item.label} passes conditional undefined to emptyOptionLabel in renderSelectRow(); use includeEmptyOption instead`,
        );
      }
    } else if (fnName === "renderSelectOptions") {
      const thirdArg = (args[2] || "").trim();
      if (!thirdArg) continue;
      if (thirdArg.startsWith("{")) {
        if (/\bemptyOptionLabel\s*:\s*[^,}]*(?:\?\s*undefined\b|:\s*undefined\b)/.test(thirdArg)) {
          errors.push(
            `[STUDIO SELECT EMPTY OPTION] ${item.label} passes conditional undefined to emptyOptionLabel in renderSelectOptions(); use includeEmptyOption instead`,
          );
        }
      } else if (/\?\s*undefined\b|:\s*undefined\b/.test(thirdArg)) {
        errors.push(
          `[STUDIO SELECT EMPTY OPTION] ${item.label} passes conditional undefined as emptyOptionLabel in renderSelectOptions(); use includeEmptyOption instead`,
        );
      }
    }
  }
}

/**
 * (g) Require a `[data-dialog-live-polite]` region inside every open `<dialog class="studio-dialog">` (`C3`).
 */
export function checkDialogLivePoliteRegions(item, errors) {
  const code = stripJsComments(item.text);
  const re = /<dialog\b[\s\S]*?<\/dialog>/g;
  let m;
  while ((m = re.exec(code)) !== null) {
    const block = m[0];
    const openTagEnd = block.indexOf(">");
    if (openTagEnd < 0) continue;
    const openTag = block.slice(0, openTagEnd + 1);
    if (!/\bclass\s*=\s*["'][^"']*\bstudio-dialog\b/.test(openTag)) {
      continue;
    }
    const inner = block.slice(openTagEnd + 1, block.length - "</dialog>".length).trim();
    if (inner === "${nothing}" || inner === "") {
      continue;
    }
    if (!/\bdata-dialog-live-polite\b/.test(inner)) {
      errors.push(
        `[STUDIO DIALOG LIVE REGION] ${item.label} renders an open <dialog class="studio-dialog"> without [data-dialog-live-polite]`,
      );
    }
  }
}

function runHandoffGuardrails(sourceEntries, allViewsText, errors) {
  const jumpRe = /\b(?:openDeviceSection|openSystemSection)\s*\(/g;
  for (const item of sourceEntries) {
    if (
      !item.relFromFrontend.startsWith("src/views/") &&
      !item.relFromFrontend.startsWith("src/components/")
    ) {
      continue;
    }
    jumpRe.lastIndex = 0;
    let m;
    while ((m = jumpRe.exec(item.text)) !== null) {
      const openParenIdx = m.index + m[0].length - 1;
      const args = splitCallArgs(item.text, openParenIdx);
      if (args.length < 2) continue;
      const focusArg = args[1];
      const literals = [];
      for (const sm of focusArg.matchAll(/(["'])([^"']+)\1/g)) {
        literals.push(sm[2]);
      }
      for (const tm of focusArg.matchAll(/`([^`$]+)`/g)) {
        literals.push(tm[1]);
      }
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
    }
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

const HARDCODED_CONTRACT_SLICE_RE =
  /\b(?:visibleCameras|sysCamerasDisp|cleaned|nextSelected|screensaver_camera_grid_entities|camera_visible_entities)\s*\.slice\s*\(\s*0\s*,\s*\d+\s*\)/g;

const BARE_I18N_LIMIT_PATTERNS = [
  { label: "up to <N>", re: /\bup to\s+(?!1\b)\d+\b/i },
  { label: "maximum <N>", re: /\bmaximum\s+\d+\b/i },
  { label: "hardcoded MB cap", re: /\b(?:exceeds|over)\s+\d+\s+MB\b|\b\d+\s+MB\s+or\s+smaller\b/i },
  { label: "first <N> visible", re: /\bfirst\s+\d+\s+visible\b/i },
  { label: "hardcoded digit range", re: /\b\d+-to-\d+-digit\b|\b\d+\s+to\s+\d+\s+digits\b/i },
  { label: "hardcoded swatch count", re: /\b\d+-swatch\b/i },
  { label: "hardcoded numeric range", re: /\((?:\d+(?:\.\d+)?)\s*(?:to|–)\s*(?:\d+(?:\.\d+)?)\s*(?:seconds|;)/i },
];

/**
 * (h) Enforce single-source contract limits across Studio TypeScript (`[STUDIO CONTRACT LIMITS]`).
 * Bans hardcoded `maxlength="<N>"` (except CSS `#RRGGBB` hex `maxlength="7"`),
 * hardcoded numeric redeclarations of contract-owned `MAX_*` constants, and raw `.slice(0, N)`
 * caps on contract-bound collections outside `src/protocol-schema.ts`.
 */
export function checkStudioContractLimits(sourceEntries, errors) {
  const constDeclRe =
    /\b(?:export\s+)?const\s+([A-Z][A-Z0-9_]+)\s*(?::[^=]+)?=\s*(\d+(?:\s*\*\s*\d+)*)\s*;/g;
  const maxLenRe = /\bmaxlength\s*=\s*["'](\d+)["']/gi;

  for (const item of sourceEntries) {
    const rel = item.relFromFrontend || item.label;
    if (rel === "src/protocol-schema.ts") continue;
    const code = stripJsComments(item.text);

    for (const m of code.matchAll(constDeclRe)) {
      const name = m[1];
      if (STUDIO_CONTRACT_CONST_NAMES.has(name)) {
        errors.push(
          `[STUDIO CONTRACT LIMITS] ${item.label} hardcodes ${name} = ${m[2]}; derive it from PROTOCOL_LIMITS / STUDIO_LIMITS`,
        );
      }
    }

    for (const m of code.matchAll(maxLenRe)) {
      if (m[1] === "7") continue; // CSS #RRGGBB hex string literal length
      errors.push(
        `[STUDIO CONTRACT LIMITS] ${item.label} uses hardcoded maxlength="${m[1]}"; bind maxlength=\${String(PROTOCOL_LIMITS.* | STUDIO_LIMITS.*)}`,
      );
    }

    for (const m of code.matchAll(HARDCODED_CONTRACT_SLICE_RE)) {
      errors.push(
        `[STUDIO CONTRACT LIMITS] ${item.label} uses hardcoded contract slice ${m[0]}; use PROTOCOL_LIMITS / STUDIO_LIMITS`,
      );
    }
  }
}

/**
 * (i) Enforce 1:1 parity between `src/i18n/en.ts`, `protocol_v1.json`, and `studio_contract.json`
 * (`[STUDIO I18N CONTRACT PARITY]`): every `device_pref_ui` label matches `PREF_LABELS`,
 * every wire option in `device_pref_specs` is covered by `PREF_OPTION_LABELS`, and
 * `EN_STRINGS` raw source contains zero bare hardcoded contract limit numerals.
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
  const cleanEn = stripJsComments(enEntry.text);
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

export function runStaticGuardrails(
  frontendDir,
  metafile,
  bundleText,
  mdiBundleText,
  i18nInput = null,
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
  }));

  const bannedApiRe = new RegExp(
    "hass" +
      "Tokens|hass-" +
      "subpage|CONF_WEB_THEME|renderYamlGenerator|\\b(?:fe" +
      "tch|call" +
      "Api)\\s*\\(",
  );
  const bannedTermRe = /\b(household|households|fleet|rooms?)\b/i;
  const bannedWindowAssignRe = new RegExp("\\bwin" + "dow\\.[A-Za-z0-9_]+\\s*=(?!=)");
  const bannedInlineHandlerRe = new RegExp(
    "\\bon" + "click\\s*=|\\bon(?:change|input|keydown|toggle)\\s*=\\s*[\"']",
  );
  const bannedInlineStyleRe = BANNED_INLINE_STYLE_RE;
  const STATE_ASSIGN_ALLOWED_FILES = new Set([
    "src/state/subscription.ts",
    "src/state/settings-save-controller.ts",
    "src/state/entity-actions-controller.ts",
    "src/state/lists-ops.ts",
    "src/state/photo-ops.ts",
  ]);

  for (const item of sourceEntries) {
    if (
      !STATE_ASSIGN_ALLOWED_FILES.has(item.relFromFrontend) &&
      /\bstore\.state\s*=(?!=)/.test(item.text)
    ) {
      errors.push(
        `[STUDIO STATE OWNER] ${item.label} mutates store.state directly; route payload writes through ingestPayload or an approved state controller`,
      );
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

    checkInlineStyles(item, errors, bannedInlineStyleRe);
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
        !/\b(?:registerTransientTimer|registerUiControlHooks|clearComboboxState|cancelActiveSortableDrag)\b/.test(
          item.text,
        )
      ) {
        errors.push(
          `[STUDIO GLOBAL LISTENERS] ${item.label} attaches a global event listener without registering disconnect cleanup`,
        );
      }
    }

    // [STUDIO I18N TOASTS] Ban hardcoded English string literals in showToast / formatWsError
    if (
      !item.relFromFrontend.startsWith("src/i18n/") &&
      /\bshowToast\s*\(\s*["'`]/.test(item.text)
    ) {
      errors.push(
        `[STUDIO I18N TOASTS] ${item.label} passes a raw string literal to showToast(); use store.t(...)`,
      );
    }
    if (
      !item.relFromFrontend.startsWith("src/i18n/") &&
      /\bformatWsError\s*\([^,]+,\s*["'`]/.test(item.text)
    ) {
      errors.push(
        `[STUDIO I18N TOASTS] ${item.label} passes a raw string literal fallback to formatWsError(); use store.t(...)`,
      );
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

  // Minified-safe runtime checks on built bundles
  const bannedRuntimeRe = new RegExp(
    "hass" + "Tokens|hass-" + "subpage|\\bfe" + "tch\\s*\\(",
  );
  for (const built of [
    { label: "custom_components/latter/frontend/latter-studio.js", text: bundleText },
    { label: "custom_components/latter/frontend/latter-studio-mdi.js", text: mdiBundleText },
  ]) {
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
  const routingText =
    sourceEntries.find((e) => e.relFromFrontend === "src/state/routing.ts")?.text ?? "";
  const groupOverlayText =
    sourceEntries.find((e) => e.relFromFrontend === "src/state/group-overlay.ts")?.text ?? "";
  const rowsControlText =
    sourceEntries.find((e) => e.relFromFrontend === "src/components/controls/rows.ts")?.text ?? "";

  checkDuplicateCfgIds(sourceEntries, errors);
  checkModalLifecycleParity(storeText, routingText, errors);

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

  // Forced-colors cascade order, contract limits & i18n parity checks
  runForcedColorsOrderGuardrail(sourceEntries, errors);
  checkStudioContractLimits(sourceEntries, errors);
  checkStudioI18nContractParity(frontendDir, sourceEntries, i18nData, errors);
  runI18nGuardrails(sourceEntries, enStrings, errors);

  if (errors.length > 0) {
    for (const e of errors) {
      process.stderr.write(`  - ${e}\n`);
    }
    throw new Error(`Studio guardrail verification failed with ${errors.length} issue(s)`);
  }
}
