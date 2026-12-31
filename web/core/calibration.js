// Auto-generated from packages/core/src by scripts/build_web.mjs — DO NOT EDIT DIRECTLY.
import { daysBetween, evaluateScenarioAt, LEVEL_CONFIG } from "./engine.js";
             
                    
                            
                          
                             
                           
                    
                    
                
                     
                    

                                     
                                                                                        
                        
                                                                  
                     
                                                                  
                     
 

/**
 * Posterior Hard-Data Meta-Calibration Loop (v1.0).
 *
 * Compares accumulated news-predicted drift (ΔN_pred) against newly released
 * hard-data structural observations (B_obs - B_0), then computes bounded
 * directional weight updates w'_cat so future news scoring self-corrects.
 */
export function runMetaCalibration(
  config                           ,
  bObsOverride         ,
  options                     = {}
)                    {
  const eta = options.learningRate ?? 0.20;
  const minW = options.minWeight ?? 0.70;
  const maxW = options.maxWeight ?? 1.30;

  const bObs = bObsOverride ?? config.bObsDefault;
  const dnPred = config.items.reduce((sum, item) => sum + item.contrib, 0);
  const bPred = config.b0 + dnPred;
  const dBObs = bObs - config.b0;
  const residual = dBObs - dnPred;

  const totalAbs = config.items.reduce((sum, item) => sum + Math.abs(item.contrib), 0) || 1;
  const avgAbs = totalAbs / Math.max(1, config.items.length);

  const updates                            = config.items.map((item) => {
    const sign = item.contrib > 0 ? 1 : item.contrib < 0 ? -1 : 0;
    const step =
      eta *
      (residual / totalAbs) *
      sign *
      (Math.abs(item.contrib) / avgAbs);
    const wNew = Math.max(minW, Math.min(maxW, item.wOld * (1 + step)));
    return {
      cat: item.cat,
      contrib: item.contrib,
      wOld: item.wOld,
      wNew,
      deltaPct: (wNew - item.wOld) * 100,
      absRate: item.absRate,
    };
  });

  return {
    period: config.period,
    targetLabel: config.targetLabel,
    b0: config.b0,
    dnPred,
    bPred,
    bObs,
    dBObs,
    residual,
    updates,
  };
}

/**
 * Walk-forward Online Closed-Loop Calibration (v1.2 Route A).
 *
 * Evaluates a scenario chronologically. Whenever the timeline reaches a
 * GroundTruthAnchor checkpoint, records the strictly out-of-sample prediction,
 * attributes decayed category contributions on (side, dim) since the previous
 * checkpoint, and updates `categoryWeights` in [minWeight, maxWeight] for all
 * subsequent events.
 */
export function evaluateClosedLoopTimeline(
  scenario                    ,
  anchors                      = scenario.groundTruthAnchors ?? [],
  evalOptions                    = {},
  calibOptions                     = {}
)   
                             
                                               
                                                                                                                                     
  {
  const eta = calibOptions.learningRate ?? 0.25;
  const minW = calibOptions.minWeight ?? 0.70;
  const maxW = calibOptions.maxWeight ?? 1.30;

  const learnedWeights                         = { ...(evalOptions.categoryWeights ?? {}) };
  const anchorsByEvent = new Map                             ();
  for (const a of anchors) {
    const list = anchorsByEvent.get(a.eventId) ?? [];
    list.push(a);
    anchorsByEvent.set(a.eventId, list);
  }

  const snapshots                  = [];
  const anchorSnapshots = new Map 
           
                                                                                                        
   ();

  let lastAnchorIdx = -1;

  for (let i = 0; i < scenario.events.length; i++) {
    const ev = scenario.events[i];
    const weightsBefore = { ...learnedWeights };
    const snap = evaluateScenarioAt(scenario, i, {
      ...evalOptions,
      categoryWeights: weightsBefore,
    });
    snapshots.push(snap);

    const matched = anchorsByEvent.get(ev.id);
    if (matched && matched.length > 0) {
      for (const anchor of matched) {
        const predicted =
          anchor.side === "A" ? snap.absA[anchor.dim] : snap.absB[anchor.dim];
        const residual = anchor.observedScore - predicted;

        // Attribute category contributions on (side, dim) over the active window
        const catContrib = new Map                ();
        for (let k = Math.max(0, lastAnchorIdx + 1); k <= i; k++) {
          const histEv = scenario.events[k];
          const cfg = LEVEL_CONFIG[histEv.level];
          const dt = daysBetween(histEv.date, ev.date);
          const decay = Math.pow(2, -dt / cfg.halfLifeDays);
          const wCat = learnedWeights[histEv.category] ?? 1.0;

          for (const imp of histEv.impacts) {
            if (imp.dim !== anchor.dim) continue;
            const dir = anchor.side === "A" ? imp.dirA : imp.dirB;
            const sig = anchor.side === "A" ? imp.sigA : imp.sigB;
            const raw = dir * cfg.S * histEv.mag * histEv.cred * wCat * imp.gamma * sig * decay;
            if (raw !== 0) {
              catContrib.set(histEv.category, (catContrib.get(histEv.category) ?? 0) + raw);
            }
          }
        }

        if (catContrib.size > 0) {
          const entries = [...catContrib.entries()];
          const totalAbs = entries.reduce((s, [, v]) => s + Math.abs(v), 0) || 1;
          const avgAbs = totalAbs / entries.length;
          for (const [cat, contrib] of entries) {
            const wOld = learnedWeights[cat] ?? 1.0;
            const sign = contrib > 0 ? 1 : -1;
            const step = eta * (residual / totalAbs) * sign * (Math.abs(contrib) / avgAbs);
            learnedWeights[cat] = Math.max(minW, Math.min(maxW, wOld * (1 + step)));
          }
        }
      }

      anchorSnapshots.set(ev.id, {
        snap,
        weightsBefore,
        weightsAfter: { ...learnedWeights },
      });
      lastAnchorIdx = i;
    }
  }

  return {
    snapshots,
    finalCategoryWeights: { ...learnedWeights },
    anchorSnapshots,
  };
}

/**
 * Quantitative Backtest Benchmark (v1.2 Route A).
 *
 * Compares static-weight news scoring (baseline) against walk-forward
 * closed-loop Meta-Calibration across historical GroundTruthAnchor points,
 * reporting RMSE, MAE, and percentage error reduction.
 */
export function runBacktestBenchmark(
  scenario                    ,
  anchors                      = scenario.groundTruthAnchors ?? [],
  evalOptions                    = {},
  calibOptions                     = {}
)                           {
  if (anchors.length === 0) {
    return {
      scenarioId: scenario.id,
      anchorCount: 0,
      baselineRmse: 0,
      calibratedRmse: 0,
      baselineMae: 0,
      calibratedMae: 0,
      rmseImprovementPct: 0,
      finalCategoryWeights: {},
      diagnostics: [],
    };
  }

  const eventIndexById = new Map                ();
  scenario.events.forEach((ev, idx) => eventIndexById.set(ev.id, idx));

  const closedLoop = evaluateClosedLoopTimeline(scenario, anchors, evalOptions, calibOptions);

  const diagnostics                               = [];
  let sumSqBase = 0;
  let sumSqCal = 0;
  let sumAbsBase = 0;
  let sumAbsCal = 0;

  for (const anchor of anchors) {
    const idx = eventIndexById.get(anchor.eventId);
    if (idx === undefined) continue;

    const baseSnap = evaluateScenarioAt(scenario, idx, evalOptions);
    const calEntry = closedLoop.anchorSnapshots.get(anchor.eventId);
    const calSnap = calEntry ? calEntry.snap : closedLoop.snapshots[idx];

    const baselinePred =
      anchor.side === "A" ? baseSnap.absA[anchor.dim] : baseSnap.absB[anchor.dim];
    const calibratedPred =
      anchor.side === "A" ? calSnap.absA[anchor.dim] : calSnap.absB[anchor.dim];

    const baselineError = baselinePred - anchor.observedScore;
    const calibratedError = calibratedPred - anchor.observedScore;

    sumSqBase += baselineError * baselineError;
    sumSqCal += calibratedError * calibratedError;
    sumAbsBase += Math.abs(baselineError);
    sumAbsCal += Math.abs(calibratedError);

    diagnostics.push({
      eventId: anchor.eventId,
      date: anchor.date,
      side: anchor.side,
      dim: anchor.dim,
      observedScore: anchor.observedScore,
      baselinePred,
      calibratedPred,
      baselineError,
      calibratedError,
      weightsAfter: calEntry ? calEntry.weightsAfter : closedLoop.finalCategoryWeights,
    });
  }

  const n = Math.max(1, diagnostics.length);
  const baselineRmse = Math.sqrt(sumSqBase / n);
  const calibratedRmse = Math.sqrt(sumSqCal / n);
  const baselineMae = sumAbsBase / n;
  const calibratedMae = sumAbsCal / n;
  const rmseImprovementPct =
    baselineRmse > 0 ? ((baselineRmse - calibratedRmse) / baselineRmse) * 100 : 0;

  return {
    scenarioId: scenario.id,
    anchorCount: diagnostics.length,
    baselineRmse,
    calibratedRmse,
    baselineMae,
    calibratedMae,
    rmseImprovementPct,
    finalCategoryWeights: closedLoop.finalCategoryWeights,
    diagnostics,
  };
}
