#!/usr/bin/env node
/**
 * Multi-Branch Scenario Tree & Regional Bloc Autonomy CLI (v2.0 Direction C).
 *
 * Evaluates 2026-2030 future branches (e.g., Baseline / AI-Quantum Leap / Strait Crisis),
 * computes probability-weighted expected spread & bounds, and prints third-pole
 * regional bloc autonomy indices (EU, ASEAN, Global South).
 */

import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { evaluateScenarioBranches } from "../packages/core/src/index.ts";

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(__dirname, "..");

const scenarioArg = process.argv[2] || "scenarios/us_cn_2022_2026.json";
const scenario = JSON.parse(readFileSync(resolve(repoRoot, scenarioArg), "utf8"));
const tree = evaluateScenarioBranches(scenario);
const signed = (v) => (v >= 0 ? "+" : "") + v.toFixed(2);

if (process.argv.includes("--json")) {
  console.log(JSON.stringify(tree, null, 2));
  process.exit(0);
}

console.log(`=== Multi-Branch Scenario Tree (v2.0): ${scenario.name} ===`);
console.log(
  `Branches: ${tree.branchCount} | Expected 2030 Scores: A=${tree.expectedAbsA.toFixed(2)} vs B=${tree.expectedAbsB.toFixed(2)} | Expected Spread=${tree.expectedFinalSpread >= 0 ? "+" : ""}${tree.expectedFinalSpread.toFixed(2)} (long-term strength ${signed(tree.expectedStrengthSpread)}, Range ${tree.spreadRange.min.toFixed(2)} .. ${tree.spreadRange.max.toFixed(2)})`
);
console.log("");

for (const br of tree.branches) {
  const s = br.finalSnapshot;
  console.log(
    `[${Math.round(br.probability * 100)}%] ${br.name} -> End ${s.event.date}`
  );
  console.log(
    `      Abs: A=${s.totalAbsA.toFixed(1)} vs B=${s.totalAbsB.toFixed(1)} (Spread ${signed(br.finalSpread)} = strength ${signed(s.totalStrengthA - s.totalStrengthB)} + news shock ${signed(s.totalShockA - s.totalShockB)}) | RelIdx: A=${s.relIdxA.toFixed(1)} B=${s.relIdxB.toFixed(1)} | Hedging Countries: ${br.finalHedgingCount}`
  );
  if (br.regionalBlocs.length > 0) {
    const blocStr = br.regionalBlocs
      .map((b) => `${b.id}: Autonomy ${b.autonomyIndex.toFixed(0)} (${b.stance})`)
      .join(" | ");
    console.log(`      Blocs: ${blocStr}`);
  }
}
