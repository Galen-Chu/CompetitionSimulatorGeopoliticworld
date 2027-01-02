// Auto-generated from packages/core/src by scripts/build_web.mjs — DO NOT EDIT DIRECTLY.
import { evaluateScenarioAt } from "./engine.js";
             
                     
              
                    
              
                    
                         
                          
                     
                  
                    

/** ln(A / B) for one year; NaN when either side has no value. */
function logRatio(indicator                    , year        )         {
  return Math.log(indicator.valuesA[year] / indicator.valuesB[year]);
}

/** Convert raw annual data to the change of the A-minus-B score gap since each series' first year. */
export function historyFromData(data             )                  {
  const gapChange                               = {};
  for (const indicator of data.indicators) {
    const years = Object.keys(indicator.valuesA).map(Number).sort();
    const first = logRatio(indicator, years[0]);
    gapChange[indicator.dim] = Object.fromEntries(
      years.map((y) => {
        const change = (logRatio(indicator, y) - first) * data.pointsPerLog;
        if (!Number.isFinite(change)) throw new Error(`Indicator "${indicator.id}" has no usable ${y} value.`);
        return [y, Math.round(change * 100) / 100 + 0];
      })
    );
  }
  return {
    source: `data/history/${data.scenarioId}.json (${data.indicators.map((i) => i.source).join("; ")})`,
    gapChange,
  };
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
 * the score gap since the scenario's base scores, read at the end of each year. Only
 * long-term strength is meant to match the data; news shock and the combined score are
 * reported next to it. `noChangeRmse` is the error of a forecast that never moves, which
 * long-term strength has to beat to be useful.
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
      const strengthChange = snap.strengthA[dim] - snap.strengthB[dim] - baseGap;
      const combinedChange = snap.absA[dim] - snap.absB[dim] - baseGap;
      points.push({
        indicatorId: indicator.id,
        dim,
        year,
        observedChange,
        strengthChange,
        newsChange: combinedChange - strengthChange,
        combinedChange,
        directionMatches: Math.sign(observedChange) === Math.sign(strengthChange),
      });
    }
  }

  const rmse = (predict                                       )         =>
    points.length
      ? Math.sqrt(points.reduce((sum, p) => sum + (predict(p) - p.observedChange) ** 2, 0) / points.length)
      : 0;
  const strengthRmse = rmse((p) => p.strengthChange);
  const noChangeRmse = rmse(() => 0);

  return {
    scenarioId: scenario.id,
    points,
    strengthRmse,
    newsRmse: rmse((p) => p.newsChange),
    combinedRmse: rmse((p) => p.combinedChange),
    noChangeRmse,
    directionHits: points.filter((p) => p.directionMatches).length,
    beatsNoChange: points.length > 0 && strengthRmse < noChangeRmse,
  };
}
