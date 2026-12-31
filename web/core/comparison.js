// Auto-generated from packages/core/src by scripts/build_web.mjs — DO NOT EDIT DIRECTLY.
import { DIMENSION_IDS } from "./engine.js";
             
                     
                
                     
                    

/**
 * Compare two bipolar rivalry snapshots (e.g., US-China 2.0 vs US-USSR Cold War 1.0)
 * across all 6 power dimensions, proxy hedging tension, and lose-lose friction ratio.
 */
export function compareScenarios(
  modernSnap               ,
  modernScenario                    ,
  benchmarkSnap               ,
  benchmarkScenario                    ,
  hedgingThreshold = 55
)                     {
  const countHedging = (snap               )         =>
    Object.values(snap.proxies).filter(
      (p) => !p.core && p.hedgingTension >= hedgingThreshold
    ).length;

  const loseLoseRatio = (sc                    )         => {
    if (sc.events.length === 0) return 0;
    const count = sc.events.filter((e) => e.regime === "lose_lose").length;
    return Math.round((100 * count) / sc.events.length);
  };

  const dimensionGaps = DIMENSION_IDS.map((dim) => {
    const modernGap = modernSnap.absA[dim] - modernSnap.absB[dim];
    const benchmarkGap = benchmarkSnap.absA[dim] - benchmarkSnap.absB[dim];
    return {
      dim,
      modernGap,
      benchmarkGap,
      divergence: modernGap - benchmarkGap,
    };
  });

  // Cosine similarity of the 6D net-gap profiles
  let dot = 0;
  let normM = 0;
  let normB = 0;
  for (const g of dimensionGaps) {
    dot += g.modernGap * g.benchmarkGap;
    normM += g.modernGap * g.modernGap;
    normB += g.benchmarkGap * g.benchmarkGap;
  }
  const denom = Math.sqrt(normM) * Math.sqrt(normB);
  const gapCosineSimilarity = denom > 0 ? dot / denom : 0;

  return {
    modernSpread: modernSnap.totalAbsA - modernSnap.totalAbsB,
    benchmarkSpread: benchmarkSnap.totalAbsA - benchmarkSnap.totalAbsB,
    modernHedgingCount: countHedging(modernSnap),
    benchmarkHedgingCount: countHedging(benchmarkSnap),
    modernLoseLosePct: loseLoseRatio(modernScenario),
    benchmarkLoseLosePct: loseLoseRatio(benchmarkScenario),
    dimensionGaps,
    gapCosineSimilarity,
  };
}
