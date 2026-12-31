#!/usr/bin/env node
/**
 * Walk-Forward Closed-Loop Backtest CLI (v1.2 Route A).
 *
 * Benchmarks static-weight scoring vs. walk-forward closed-loop Meta-Calibration
 * on scenarios containing `groundTruthAnchors` (e.g., Cold War 1947-1991).
 */

import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { runBacktestBenchmark } from "../packages/core/src/index.ts";

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(__dirname, "..");

const scenarioArg = process.argv[2] || "scenarios/cold_war_1947_1991.json";
const scenarioPath = resolve(repoRoot, scenarioArg);
const scenario = JSON.parse(readFileSync(scenarioPath, "utf8"));

const result = runBacktestBenchmark(scenario, scenario.groundTruthAnchors ?? []);

if (process.argv.includes("--json")) {
  console.log(JSON.stringify(result, null, 2));
  process.exit(0);
}

console.log(`=== Walk-Forward Backtest Benchmark: ${scenario.id} ===`);
console.log(`Ground-Truth Anchors : ${result.anchorCount}`);
console.log(
  `Baseline  (static w) : RMSE = ${result.baselineRmse.toFixed(3)} | MAE = ${result.baselineMae.toFixed(3)}`
);
console.log(
  `Calibrated (online)  : RMSE = ${result.calibratedRmse.toFixed(3)} | MAE = ${result.calibratedMae.toFixed(3)}`
);
console.log(
  `RMSE Delta           : ${result.rmseImprovementPct >= 0 ? "-" : "+"}${Math.abs(result.rmseImprovementPct).toFixed(2)}% error`
);
console.log("");
console.log(
  `${"Event".padEnd(6)} ${"Date".padEnd(11)} ${"Target".padEnd(7)} ${"Obs".padStart(6)} ${"Base".padStart(7)} ${"Calib".padStart(7)} ${"Err(B)".padStart(8)} ${"Err(C)".padStart(8)}`
);
console.log("-".repeat(66));
for (const d of result.diagnostics) {
  console.log(
    `${d.eventId.padEnd(6)} ${d.date.padEnd(11)} ${(d.side + ":" + d.dim).padEnd(7)} ${d.observedScore.toFixed(1).padStart(6)} ${d.baselinePred.toFixed(2).padStart(7)} ${d.calibratedPred.toFixed(2).padStart(7)} ${(d.baselineError >= 0 ? "+" : "") + d.baselineError.toFixed(2).padStart(7)} ${(d.calibratedError >= 0 ? "+" : "") + d.calibratedError.toFixed(2).padStart(7)}`
  );
}
console.log("");
console.log("Final Learned Category Weights:", JSON.stringify(
  Object.fromEntries(Object.entries(result.finalCategoryWeights).map(([k, v]) => [k, Number(v.toFixed(4))]))
));
