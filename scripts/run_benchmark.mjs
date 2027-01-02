#!/usr/bin/env node
/**
 * Check the US-China scenario against real annual data.
 * Reports the result as it is: a poor score is not a failure of this command.
 */

import { readFileSync } from "node:fs";

import { runRelativeBenchmark } from "../packages/core/src/index.ts";

const load = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
const scenario = load("../scenarios/us_cn_2022_2026.json");
const benchmark = load("../data/benchmarks/us_cn_2022_2026.json");
const result = runRelativeBenchmark(scenario, benchmark);

if (process.argv.includes("--json")) {
  console.log(JSON.stringify(result, null, 2));
  process.exit(0);
}

const signed = (v) => (v >= 0 ? "+" : "") + v.toFixed(2);
console.log(`=== Relative Benchmark: ${scenario.id} (A-B gap change since ${benchmark.baseYear}) ===`);
console.log(`Data retrieved: ${benchmark.retrievedAt} | ${benchmark.pointsPerLog} points per unit of ln(A/B)`);
for (const p of result.points) {
  console.log(
    `${p.dim} ${p.indicatorId.padEnd(18)} ${p.year}  data ${signed(p.observedChange).padStart(6)}  model ${signed(p.modelChange).padStart(6)}  ${p.directionMatches ? "same direction" : "opposite"}`
  );
}
console.log(`Direction    : ${result.directionHits} of ${result.points.length} match`);
console.log(`Model RMSE   : ${result.modelRmse.toFixed(2)}`);
console.log(`No-change    : ${result.noChangeRmse.toFixed(2)}`);
console.log(result.beatsNoChange ? "The model beats the no-change forecast." : "The model does NOT beat the no-change forecast.");
