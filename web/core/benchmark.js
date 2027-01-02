// Auto-generated from packages/core/src by scripts/build_web.mjs — DO NOT EDIT DIRECTLY.
import { evaluateFullTimeline } from "./engine.js";
             
              
                    
                    
                         
                          
                     
                    

/**
 * Compare the simulated A-minus-B gap with real annual data.
 *
 * Both sides of the comparison are changes, not levels: the data side is the change in
 * ln(A / B) since `baseYear`, scaled by `pointsPerLog`; the model side is the change in
 * the score gap since the scenario's base scores. `noChangeRmse` is the error of a
 * forecast that never moves, which a useful model has to beat.
 */
export function runRelativeBenchmark(
  scenario                    ,
  benchmark                   ,
  options                    = {}
)                          {
  if (benchmark.scenarioId !== scenario.id) {
    throw new Error(`Benchmark is for "${benchmark.scenarioId}", not "${scenario.id}".`);
  }
  const timeline = evaluateFullTimeline(scenario, options);
  const points                           = [];

  for (const indicator of benchmark.indicators) {
    const dim              = indicator.dim;
    const logRatio = (year        )         =>
      Math.log(indicator.valuesA[year] / indicator.valuesB[year]);
    const base = logRatio(String(benchmark.baseYear));
    if (!Number.isFinite(base)) {
      throw new Error(`Indicator "${indicator.id}" has no usable ${benchmark.baseYear} value.`);
    }
    const baseGap = scenario.baseScores.A[dim] - scenario.baseScores.B[dim];

    for (const year of Object.keys(indicator.valuesA).sort()) {
      if (Number(year) <= benchmark.baseYear || !Number.isFinite(logRatio(year))) continue;
      // Annual data is compared with the last snapshot of that year; skip years without events.
      const snap = timeline.filter((s) => s.event.date.startsWith(`${year}-`)).at(-1);
      if (!snap) continue;
      const observedChange = (logRatio(year) - base) * benchmark.pointsPerLog;
      const modelChange = snap.absA[dim] - snap.absB[dim] - baseGap;
      points.push({
        indicatorId: indicator.id,
        dim,
        year: Number(year),
        eventId: snap.event.id,
        observedChange,
        modelChange,
        directionMatches: Math.sign(observedChange) === Math.sign(modelChange),
      });
    }
  }

  const rmse = (errors          )         =>
    errors.length ? Math.sqrt(errors.reduce((sum, e) => sum + e * e, 0) / errors.length) : 0;
  const modelRmse = rmse(points.map((p) => p.modelChange - p.observedChange));
  const noChangeRmse = rmse(points.map((p) => p.observedChange));

  return {
    scenarioId: scenario.id,
    points,
    modelRmse,
    noChangeRmse,
    directionHits: points.filter((p) => p.directionMatches).length,
    beatsNoChange: points.length > 0 && modelRmse < noChangeRmse,
  };
}
