#!/usr/bin/env node
/**
 * Zero-dependency web bundle builder (v1.1 P0).
 *
 * Keeps `packages/core/src/*.ts` and `scenarios/*.json` as the SINGLE source of truth:
 * 1. Transpiles `packages/core/src/*.ts` into browser-ready ES modules under `web/core/*.js`
 *    using Node 22's built-in `module.stripTypeScriptTypes`.
 * 2. Mirrors `scenarios/*.json` into `web/scenarios/` and generates `web/scenarios/manifest.json`.
 *
 * Flags:
 *   --check   Verify that `web/core/` and `web/scenarios/` match source outputs without modifying files.
 */

import { mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(__dirname, "..");
const coreSrcDir = join(repoRoot, "packages/core/src");
const scenariosSrcDir = join(repoRoot, "scenarios");
const webCoreDir = join(repoRoot, "web/core");
const webScenariosDir = join(repoRoot, "web/scenarios");
const webNewsDir = join(repoRoot, "web/news");
const benchmarksSrcDir = join(repoRoot, "data/benchmarks");
const webBenchmarksDir = join(repoRoot, "web/benchmarks");
const newsCandidatesSrc = join(repoRoot, "data/news/latest_candidates.json");

const checkOnly = process.argv.includes("--check");

function transpileTsToBrowserEsm(tsSource) {
  const stripped = stripTypeScriptTypes(tsSource, { mode: "strip" });
  // Rewrite relative .ts specifiers to .js for native browser ESM resolution
  const rewritten = stripped.replace(
    /((?:from|import)\s+["']\.\/[^"']+?)\.ts(["'])/g,
    "$1.js$2"
  );
  // Remove blank-only lines left behind by stripped `import type` blocks while keeping formatting tidy
  return `// Auto-generated from packages/core/src by scripts/build_web.mjs — DO NOT EDIT DIRECTLY.\n${rewritten.trimStart()}`;
}

function computeExpectedOutputs() {
  const outputs = new Map();

  // 1. Core TS -> web/core/*.js
  const tsFiles = readdirSync(coreSrcDir)
    .filter((f) => f.endsWith(".ts"))
    .sort();

  for (const file of tsFiles) {
    const src = readFileSync(join(coreSrcDir, file), "utf8");
    const outName = file.replace(/\.ts$/, ".js");
    const outContent =
      file === "types.ts"
        ? "// Type-only module stub for browser ESM compatibility.\nexport {};\n"
        : transpileTsToBrowserEsm(src);
    outputs.set(join(webCoreDir, outName), outContent);
  }

  // 2. Scenarios -> web/scenarios/*.json + manifest.json
  const scenarioFiles = readdirSync(scenariosSrcDir)
    .filter((f) => f.endsWith(".json"))
    .sort();

  const manifestEntries = [];
  for (const file of scenarioFiles) {
    const raw = readFileSync(join(scenariosSrcDir, file), "utf8");
    const parsed = JSON.parse(raw);
    outputs.set(join(webScenariosDir, file), raw);
    manifestEntries.push({
      id: parsed.id,
      name: parsed.name,
      description: parsed.description || "",
      file: `./scenarios/${file}`,
      sideA: parsed.sideA,
      sideB: parsed.sideB,
      eventCount: Array.isArray(parsed.events) ? parsed.events.length : 0,
      proxyCount: parsed.proxies ? Object.keys(parsed.proxies).length : 0,
    });
  }

  // Preferred default order: us_cn first, cold_war second, us_jp third, then game_mod & others
  const priority = {
    us_cn_2022_2026: 0,
    cold_war_1947_1991: 1,
    us_jp_1980_1995: 2,
    game_mod_template: 3,
  };
  manifestEntries.sort(
    (a, b) => (priority[a.id] ?? 99) - (priority[b.id] ?? 99) || a.id.localeCompare(b.id)
  );

  outputs.set(
    join(webScenariosDir, "manifest.json"),
    JSON.stringify(
      {
        schemaVersion: "1.1.0",
        scenarios: manifestEntries,
      },
      null,
      2
    ) + "\n"
  );

  // 3. Optional real-time news candidate inbox -> web/news/latest_candidates.json
  if (existsSync(newsCandidatesSrc)) {
    outputs.set(
      join(webNewsDir, "latest_candidates.json"),
      readFileSync(newsCandidatesSrc, "utf8")
    );
  }

  // 4. Real-data benchmarks -> web/benchmarks/<scenarioId>.json
  for (const file of readdirSync(benchmarksSrcDir).filter((f) => f.endsWith(".json")).sort()) {
    outputs.set(join(webBenchmarksDir, file), readFileSync(join(benchmarksSrcDir, file), "utf8"));
  }

  return outputs;
}

const expected = computeExpectedOutputs();

if (checkOnly) {
  let mismatches = 0;
  for (const [targetPath, content] of expected.entries()) {
    if (!existsSync(targetPath)) {
      console.error(`[MISS] ${targetPath}`);
      mismatches++;
      continue;
    }
    const actual = readFileSync(targetPath, "utf8");
    if (actual !== content) {
      console.error(`[DIFF] ${targetPath} is out of sync with source. Run: npm run build:web`);
      mismatches++;
    }
  }
  if (mismatches > 0) {
    process.exit(1);
  }
  console.log(`[OK] web/core, web/scenarios, web/news & web/benchmarks are in sync (${expected.size} files verified).`);
  process.exit(0);
}

rmSync(webCoreDir, { recursive: true, force: true });
rmSync(webScenariosDir, { recursive: true, force: true });
rmSync(webNewsDir, { recursive: true, force: true });
rmSync(webBenchmarksDir, { recursive: true, force: true });
mkdirSync(webCoreDir, { recursive: true });
mkdirSync(webScenariosDir, { recursive: true });
mkdirSync(webBenchmarksDir, { recursive: true });
if (existsSync(newsCandidatesSrc)) {
  mkdirSync(webNewsDir, { recursive: true });
}

for (const [targetPath, content] of expected.entries()) {
  writeFileSync(targetPath, content, "utf8");
}

console.log(
  `Built web bundle: ${expected.size} files written to web/core/, web/scenarios/, web/news/, and web/benchmarks/.`
);
