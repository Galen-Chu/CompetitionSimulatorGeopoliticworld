// Auto-generated from packages/core/src by scripts/build_web.mjs — DO NOT EDIT DIRECTLY.
import { evaluateScenarioAt } from "./engine.js";
             
                     
              
                    
                    
                         
                          
                     
                    

/** ln(A / B) for one year; NaN when either side has no value. */
function logRatio(indicator                    , year        )         {
  return Math.log(indicator.valuesA[year] / indicator.valuesB[year]);
}

/**
 * Yearly change of the A-minus-B score gap: least-squares slope of ln(A / B) over
 * `trendYears`, in score points. Uses no data after the last of those years.
 */
export function estimateTrend(benchmark                   , indicator                    )         {
  const [from, to] = benchmark.trendYears;
  const mid = (from + to) / 2;
  let num = 0;
  let den = 0;
  for (let year = from; year <= to; year++) {
    num += (year - mid) * logRatio(indicator, year);
    den += (year - mid) ** 2;
  }
  const slope = (num / den) * benchmark.pointsPerLog;
  if (!Number.isFinite(slope)) {
    throw new Error(`Indicator "${indicator.id}" needs a value for every year from ${from} to ${to}.`);
  }
  return slope;
}

/**
 * Compare the simulated A-minus-B gap with real annual data.
 *
 * Both sides of the comparison are changes, not levels: the data side is the change in
 * ln(A / B) since `baseYear`, scaled by `pointsPerLog`; the model side is the change in
 * the score gap since the scenario's base scores, read at the end of each year so that
 * it does not depend on how recently the last event happened. `noChangeRmse` is the
 * error of a forecast that never moves, which a useful model has to beat.
 */
export function runRelativeBenchmark(
  scenario                    ,
  benchmark                   ,
  options                    = {}
)                          {
  if (benchmark.scenarioId !== scenario.id) {
    throw new Error(`Benchmark is for "${benchmark.scenarioId}", not "${scenario.id}".`);
  }
  const points                           = [];

  for (const indicator of benchmark.indicators) {
    const dim              = indicator.dim;
    const base = logRatio(indicator, benchmark.baseYear);
    if (!Number.isFinite(base)) {
      throw new Error(`Indicator "${indicator.id}" has no usable ${benchmark.baseYear} value.`);
    }
    const baseGap = scenario.baseScores.A[dim] - scenario.baseScores.B[dim];

    for (const year of Object.keys(indicator.valuesA).map(Number).sort()) {
      if (year <= benchmark.baseYear || !Number.isFinite(logRatio(indicator, year))) continue;
      const asOf = `${year}-12-31`;
      const idx = scenario.events.filter((e) => e.date <= asOf).length - 1;
      if (idx < 0) continue;
      const snap = evaluateScenarioAt(scenario, idx, { ...options, asOf });
      const observedChange = (logRatio(indicator, year) - base) * benchmark.pointsPerLog;
      const modelChange = snap.absA[dim] - snap.absB[dim] - baseGap;
      const trendChange = snap.trendGap[dim];
      points.push({
        indicatorId: indicator.id,
        dim,
        year,
        observedChange,
        modelChange,
        trendChange,
        newsChange: modelChange - trendChange,
        directionMatches: Math.sign(observedChange) === Math.sign(modelChange),
      });
    }
  }

  const rmse = (predict                                       )         =>
    points.length
      ? Math.sqrt(points.reduce((sum, p) => sum + (predict(p) - p.observedChange) ** 2, 0) / points.length)
      : 0;
  const modelRmse = rmse((p) => p.modelChange);
  const noChangeRmse = rmse(() => 0);

  return {
    scenarioId: scenario.id,
    points,
    modelRmse,
    trendRmse: rmse((p) => p.trendChange),
    newsRmse: rmse((p) => p.newsChange),
    noChangeRmse,
    directionHits: points.filter((p) => p.directionMatches).length,
    beatsNoChange: points.length > 0 && modelRmse < noChangeRmse,
  };
}
