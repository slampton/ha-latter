#!/usr/bin/env node
/**
 * Latter Studio Build CLI (`D-024`, `D-061`, `D-062`, `D-078`, `D-111`).
 *
 * Orchestrates `tsc --noEmit`, stock `esbuild` code-splitting (`latter-studio.js` + lazy
 * `latter-studio-chunk-*.js` feature islands + lazy `latter-studio-mdi.js`), deterministic
 * `.gz`/`.br` precompression (`build/assets.mjs`), `studio/locales/en.json` emission,
 * V8 ESM syntax verification, and TypeScript AST guardrails (`build/guardrails.mjs`):
 *
 *   node build.mjs              -> Build bundles + chunks + `.gz`/`.br` + `en.json` and run guardrails
 *   node build.mjs --typecheck  -> Run `tsc --noEmit` + in-memory esbuild + V8 syntax + guardrails
 *   node build.mjs --check      -> Run `--typecheck` + verify committed bundles, chunks, `.gz`/`.br`, and `en.json`
 *   node build.mjs --watch      -> Watch `src/` and rebuild incrementally on every save
 */

import { spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import * as esbuild from "esbuild";
import ts from "typescript";
import {
  assertExactUtf8File,
  verifyCompressedAssets,
  writeCompressedAssets,
} from "./build/assets.mjs";
import { runStaticGuardrails } from "./build/guardrails.mjs";
import "./src/lib/node-ts-loader.mjs";

const __filename = fileURLToPath(import.meta.url);
const FRONTEND_DIR = path.dirname(__filename);

const FRONTEND_OUT_DIR = path.resolve(
  FRONTEND_DIR,
  "..",
  "custom_components",
  "latter",
  "frontend",
);
const OUT_FILE = path.join(FRONTEND_OUT_DIR, "latter-studio.js");
const OUT_MDI_FILE = path.join(FRONTEND_OUT_DIR, "latter-studio-mdi.js");
const OUT_ICONS_FILE = path.join(FRONTEND_OUT_DIR, "latter-icons.js");
const OUT_EN_JSON_FILE = path.resolve(
  FRONTEND_DIR,
  "..",
  "custom_components",
  "latter",
  "studio",
  "locales",
  "en.json",
);

const AUTO_GEN_BANNER = "// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.";

function normalizeFsPath(p) {
  const resolved = path.resolve(p);
  return process.platform === "win32" ? resolved.toLowerCase() : resolved;
}

function runMandatoryTsc(frontendDir) {
  const tscBin = path.join(frontendDir, "node_modules", "typescript", "bin", "tsc");
  if (!fs.existsSync(tscBin)) {
    throw new Error(
      "Missing local TypeScript compiler (`node_modules/typescript/bin/tsc`) — run `npm --prefix frontend_src ci` first",
    );
  }
  const res = spawnSync(
    process.execPath,
    [tscBin, "--noEmit", "-p", path.join(frontendDir, "tsconfig.json")],
    { cwd: frontendDir, encoding: "utf8" },
  );
  if (res.status !== 0) {
    process.stderr.write(res.stdout || "");
    process.stderr.write(res.stderr || "");
    throw new Error("tsc --noEmit failed");
  }
}

function verifyEsmSyntax(code, label) {
  const parseRes = spawnSync(process.execPath, ["--input-type=module", "--check"], {
    input: code,
    encoding: "utf8",
  });
  if (parseRes.status !== 0) {
    process.stderr.write(parseRes.stderr || "");
    throw new Error(`Generated ESM bundle (${label}) failed V8 module syntax check`);
  }
}

async function buildEnLocaleJson(frontendDir) {
  const enI18nFile = path.join(frontendDir, "src", "i18n", "en.ts");
  if (!fs.existsSync(enI18nFile)) {
    throw new Error("Missing src/i18n/en.ts");
  }
  const bust = `?t=${Date.now()}_${Math.random().toString(36).slice(2)}`;
  const mod = await import(`${pathToFileURL(enI18nFile).href}${bust}`);
  if (typeof mod.buildStudioEnLocaleCatalog !== "function" || !mod.EN_STRINGS) {
    throw new Error("src/i18n/en.ts must export EN_STRINGS and buildStudioEnLocaleCatalog()");
  }
  const catalog = mod.buildStudioEnLocaleCatalog();
  if (!catalog || typeof catalog !== "object") {
    throw new Error("buildStudioEnLocaleCatalog() did not return a valid catalog object");
  }
  return {
    enLocaleJson: JSON.stringify(catalog, null, 2) + "\n",
    enStrings: mod.EN_STRINGS,
    prefLabels: mod.PREF_LABELS ?? null,
    prefOptionLabels: mod.PREF_OPTION_LABELS ?? null,
  };
}

function listExistingSplitChunks(outDir) {
  if (!fs.existsSync(outDir)) return [];
  const baseNames = new Set();
  for (const name of fs.readdirSync(outDir)) {
    if (!name.startsWith("latter-studio-chunk-")) continue;
    const base = name.replace(/\.(?:gz|br)$/, "");
    if (base.endsWith(".js")) {
      baseNames.add(base);
    }
  }
  return Array.from(baseNames).sort();
}

export async function buildBundles(frontendDir, { skipTsc = false } = {}) {
  if (!skipTsc) {
    runMandatoryTsc(frontendDir);
  }

  const mdiChunksFile = path.join(frontendDir, "src", "mdi-chunks.ts");
  const mdiCatalogFile = path.join(frontendDir, "src", "mdi-catalog.ts");
  const mdiChunksRaw = fs.readFileSync(mdiChunksFile, "utf8");
  const countMatch = /\bexport\s+const\s+MDI_TOTAL_ICON_COUNT\s*=\s*(\d+)\s*;/.exec(mdiChunksRaw);
  if (!countMatch) {
    throw new Error(
      "Could not locate `export const MDI_TOTAL_ICON_COUNT = <N>;` in src/mdi-chunks.ts",
    );
  }
  const mdiTotalIconCount = Number(countMatch[1]);

  // 1. Build lazy MDI catalog chunk (`latter-studio-mdi.js`)
  const mdiResult = await esbuild.build({
    absWorkingDir: frontendDir,
    entryPoints: ["src/mdi-chunks.ts"],
    bundle: true,
    write: false,
    format: "esm",
    target: "es2023",
    minify: true,
    banner: { js: AUTO_GEN_BANNER },
  });
  const mdiBundle = mdiResult.outputFiles[0]?.text;
  if (!mdiBundle) {
    throw new Error("esbuild produced empty output for src/mdi-chunks.ts");
  }
  const mdiBuf = Buffer.from(mdiBundle, "utf8");
  const mdiDigest = crypto.createHash("sha256").update(mdiBuf).digest("hex").slice(0, 16);
  const mdiChunkUrl = `./latter-studio-mdi.js?v=${mdiDigest}`;

  // 2. Build code-split Studio bundle (`latter-studio.js` + lazy `latter-studio-chunk-*.js`)
  const stylesDirNorm = normalizeFsPath(path.join(frontendDir, "src", "styles"));
  const minifyLitCssPlugin = {
    name: "latter-minify-lit-css",
    setup(build) {
      build.onLoad({ filter: /\.ts$/ }, async (args) => {
        const normPath = normalizeFsPath(args.path);
        if (!normPath.startsWith(stylesDirNorm + path.sep)) return null;
        const raw = fs.readFileSync(args.path, "utf8");
        const sf = ts.createSourceFile(
          args.path,
          raw,
          ts.ScriptTarget.Latest,
          true,
          ts.ScriptKind.TS,
        );
        const replacements = [];
        const visit = (node) => {
          if (
            ts.isTaggedTemplateExpression(node) &&
            ts.isIdentifier(node.tag) &&
            node.tag.text === "css" &&
            ts.isNoSubstitutionTemplateLiteral(node.template)
          ) {
            replacements.push({
              start: node.template.getStart(sf),
              end: node.template.getEnd(),
              cssText: node.template.text,
            });
          }
          ts.forEachChild(node, visit);
        };
        visit(sf);
        if (replacements.length === 0) return null;
        let out = raw;
        for (let i = replacements.length - 1; i >= 0; i -= 1) {
          const rep = replacements[i];
          const min = await esbuild.transform(rep.cssText, {
            loader: "css",
            minify: true,
          });
          const escaped = min.code
            .trim()
            .replace(/\\/g, "\\\\")
            .replace(/`/g, "\\`")
            .replace(/\$\{/g, "\\${");
          out = `${out.slice(0, rep.start)}\`${escaped}\`${out.slice(rep.end)}`;
        }
        return { contents: out, loader: "ts" };
      });
    },
  };

  const mdiChunksNorm = normalizeFsPath(mdiChunksFile);
  const mdiCatalogNorm = normalizeFsPath(mdiCatalogFile);
  const lazyMdiPlugin = {
    name: "latter-lazy-mdi",
    setup(build) {
      build.onResolve({ filter: /^\.\/latter-studio-mdi\.js(?:\?.*)?$/ }, (args) => ({
        path: args.path,
        external: true,
      }));
      build.onLoad({ filter: /mdi-chunks\.ts$/ }, (args) => {
        if (normalizeFsPath(args.path) !== mdiChunksNorm) return null;
        return {
          contents: `export const MDI_TOTAL_ICON_COUNT = ${mdiTotalIconCount};\nexport const PACKED_MDI_CHUNKS = [];\nexport const MDI_SEARCH_SYNONYMS = {};\n`,
          loader: "ts",
        };
      });
      build.onLoad({ filter: /mdi-catalog\.ts$/ }, (args) => {
        if (normalizeFsPath(args.path) !== mdiCatalogNorm) return null;
        const raw = fs.readFileSync(args.path, "utf8");
        const rewritten = raw.replace(
          /"__LATTER_MDI_CHUNK_URL__"/g,
          JSON.stringify(mdiChunkUrl),
        );
        if (!rewritten.includes(mdiChunkUrl)) {
          throw new Error("Failed to inject hashed MDI chunk URL into src/mdi-catalog.ts");
        }
        return {
          contents: rewritten,
          loader: "ts",
        };
      });
    },
  };

  const coreResult = await esbuild.build({
    absWorkingDir: frontendDir,
    entryPoints: { "latter-studio": "src/latter-studio.ts" },
    outdir: FRONTEND_OUT_DIR,
    bundle: true,
    splitting: true,
    write: false,
    format: "esm",
    target: "es2023",
    minify: true,
    metafile: true,
    chunkNames: "latter-studio-chunk-[name]-[hash]",
    banner: { js: AUTO_GEN_BANNER },
    plugins: [minifyLitCssPlugin, lazyMdiPlugin],
  });

  const emittedFiles = (coreResult.outputFiles || [])
    .filter((f) => f.path.endsWith(".js"))
    .map((f) => ({
      name: path.basename(f.path),
      outPath: path.join(FRONTEND_OUT_DIR, path.basename(f.path)),
      text: f.text,
      buf: Buffer.from(f.text, "utf8"),
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
  const entryFile = emittedFiles.find((f) => f.name === "latter-studio.js");
  if (!entryFile) {
    throw new Error("esbuild produced no entry bundle for src/latter-studio.ts");
  }
  const chunkFiles = emittedFiles.filter((f) => f.name !== "latter-studio.js");
  const metafile = coreResult.metafile;
  const srcModuleCount = Object.keys(metafile?.inputs || {}).filter((k) =>
    k.replace(/\\/g, "/").startsWith("src/"),
  ).length;

  // 3. Verify generated ESM syntax under V8 for entry + every lazy chunk + MDI
  for (const f of emittedFiles) {
    verifyEsmSyntax(f.text, f.name);
  }
  verifyEsmSyntax(mdiBundle, "latter-studio-mdi.js");
  const { enLocaleJson, enStrings, prefLabels, prefOptionLabels } =
    await buildEnLocaleJson(frontendDir);

  return {
    bundle: entryFile.text,
    bundleBuf: entryFile.buf,
    chunkFiles,
    emittedFiles,
    mdiBundle,
    mdiBuf,
    mdiDigest,
    enLocaleJson,
    enStrings,
    prefLabels,
    prefOptionLabels,
    metafile,
    srcModuleCount,
  };
}

export function writeBuildOutputs(built) {
  fs.mkdirSync(FRONTEND_OUT_DIR, { recursive: true });
  fs.mkdirSync(path.dirname(OUT_EN_JSON_FILE), { recursive: true });

  const emittedChunkNames = new Set(built.chunkFiles.map((f) => f.name));
  for (const existing of listExistingSplitChunks(FRONTEND_OUT_DIR)) {
    if (!emittedChunkNames.has(existing)) {
      for (const suffix of ["", ".gz", ".br"]) {
        const orphan = path.join(FRONTEND_OUT_DIR, `${existing}${suffix}`);
        if (fs.existsSync(orphan)) {
          fs.unlinkSync(orphan);
        }
      }
    }
  }

  for (const f of built.emittedFiles) {
    fs.writeFileSync(f.outPath, f.buf);
    writeCompressedAssets(f.outPath, f.buf);
  }
  fs.writeFileSync(OUT_MDI_FILE, built.mdiBuf);
  writeCompressedAssets(OUT_MDI_FILE, built.mdiBuf);
  if (fs.existsSync(OUT_ICONS_FILE)) {
    writeCompressedAssets(OUT_ICONS_FILE, fs.readFileSync(OUT_ICONS_FILE));
  }
  fs.writeFileSync(OUT_EN_JSON_FILE, Buffer.from(built.enLocaleJson, "utf8"));
}

async function runWatchMode(frontendDir) {
  let timer = null;
  let running = false;
  let rerun = false;

  const rebuild = async (reason) => {
    if (running) {
      rerun = true;
      return;
    }
    running = true;
    const t0 = Date.now();
    try {
      const built = await buildBundles(frontendDir, { skipTsc: false });
      writeBuildOutputs(built);
      const elapsed = Date.now() - t0;
      process.stdout.write(
        `[watch] Rebuilt (${reason}) in ${elapsed}ms: ${built.bundleBuf.length} B core + ${built.chunkFiles.length} lazy chunks\n`,
      );
    } catch (err) {
      process.stderr.write(
        `[watch] Build error: ${err instanceof Error ? err.message : String(err)}\n`,
      );
    } finally {
      running = false;
      if (rerun) {
        rerun = false;
        void rebuild("queued change");
      }
    }
  };

  await rebuild("initial");
  const srcDir = path.join(frontendDir, "src");
  process.stdout.write(`[watch] Watching ${srcDir} for changes (Ctrl+C to stop)...\n`);
  fs.watch(srcDir, { recursive: true }, (_eventType, filename) => {
    if (!filename || !String(filename).endsWith(".ts")) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      void rebuild(String(filename));
    }, 120);
  });
}

const isMainCli =
  Boolean(process.argv[1]) && normalizeFsPath(process.argv[1]) === normalizeFsPath(__filename);

if (isMainCli) {
  const args = new Set(process.argv.slice(2));
  const modeCheck = args.has("--check");
  const modeTypecheckOnly = args.has("--typecheck");
  const modeWatch = args.has("--watch");

  if (modeWatch) {
    await runWatchMode(FRONTEND_DIR);
  } else {
    try {
      const built = await buildBundles(FRONTEND_DIR);
      const {
        bundle,
        bundleBuf,
        chunkFiles,
        emittedFiles,
        mdiBundle,
        mdiBuf,
        mdiDigest,
        enLocaleJson,
        enStrings,
        prefLabels,
        prefOptionLabels,
        metafile,
        srcModuleCount,
      } = built;
      const i18nData = { enStrings, prefLabels, prefOptionLabels };
      const allBuiltBundles = [
        ...emittedFiles.map((f) => ({
          label: `custom_components/latter/frontend/${f.name}`,
          text: f.text,
        })),
        { label: "custom_components/latter/frontend/latter-studio-mdi.js", text: mdiBundle },
      ];

      if (modeTypecheckOnly && !modeCheck) {
        runStaticGuardrails(FRONTEND_DIR, metafile, bundle, mdiBundle, i18nData, allBuiltBundles);
        process.stdout.write(
          `tsc --noEmit, zero-cycle DAG & AST guardrails verified (${srcModuleCount} src modules, ${bundleBuf.length} B core + ${chunkFiles.length} lazy chunks + ${mdiBuf.length} B lazy MDI [v=${mdiDigest}]).\n`,
        );
        process.exit(0);
      }

      if (modeCheck) {
        const expectedChunks = new Set(chunkFiles.map((f) => f.name));
        for (const existing of listExistingSplitChunks(FRONTEND_OUT_DIR)) {
          if (!expectedChunks.has(existing)) {
            throw new Error(
              `Stale split chunk in custom_components/latter/frontend/${existing} — rebuild with \`node frontend_src/build.mjs\``,
            );
          }
        }
        for (const f of emittedFiles) {
          assertExactUtf8File(
            f.outPath,
            f.text,
            `custom_components/latter/frontend/${f.name}`,
          );
          verifyCompressedAssets(f.outPath, f.buf, f.name);
        }
        assertExactUtf8File(
          OUT_MDI_FILE,
          mdiBundle,
          "custom_components/latter/frontend/latter-studio-mdi.js",
        );
        assertExactUtf8File(
          OUT_EN_JSON_FILE,
          enLocaleJson,
          "custom_components/latter/studio/locales/en.json",
        );
        verifyCompressedAssets(OUT_MDI_FILE, mdiBuf, "latter-studio-mdi.js");
        verifyCompressedAssets(OUT_ICONS_FILE, fs.readFileSync(OUT_ICONS_FILE), "latter-icons.js");
        runStaticGuardrails(FRONTEND_DIR, metafile, bundle, mdiBundle, i18nData, allBuiltBundles);
        process.stdout.write(
          `Studio check PASSED (${srcModuleCount} src modules, ${bundleBuf.length} B core + ${chunkFiles.length} lazy chunks + ${mdiBuf.length} B lazy MDI [v=${mdiDigest}], .gz/.br + locales/en.json in sync, 0 DAG/AST guardrail issues).\n`,
        );
        process.exit(0);
      }

      writeBuildOutputs(built);
      runStaticGuardrails(FRONTEND_DIR, metafile, bundle, mdiBundle, i18nData, allBuiltBundles);
      process.stdout.write(
        `Built Latter Studio (${srcModuleCount} src modules: ${bundleBuf.length} B core + ${chunkFiles.length} lazy chunks + ${mdiBuf.length} B lazy MDI [v=${mdiDigest}], .gz/.br + studio/locales/en.json synced).\n`,
      );
    } catch (err) {
      process.stderr.write(
        `Studio build error: ${err instanceof Error ? err.message : String(err)}\n`,
      );
      process.exit(1);
    }
  }
}
