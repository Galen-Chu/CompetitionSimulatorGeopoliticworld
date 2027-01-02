// Auto-generated from packages/core/src by scripts/build_web.mjs — DO NOT EDIT DIRECTLY.
import { evaluateFullTimeline } from "./engine.js";
             
                         
                    
                
                      
                     
                      
                    

/**
 * Compute Third-Pole Regional Bloc metrics (e.g., EU, ASEAN, Global South)
 * from a PowerSnapshot, measuring dual-axis positioning and strategic autonomy.
 */
export function evaluateRegionalBlocs(
  scenario                    ,
  snapshot               
)                        {
  const blocs = scenario.regionalBlocs ?? [];
  return blocs.map((bloc) => {
    const validMembers = bloc.members.filter((iso) => Boolean(snapshot.proxies[iso]));
    const n = Math.max(1, validMembers.length);

    let sumSec = 0;
    let sumEco = 0;
    let sumComp = 0;
    let sumTension = 0;

    for (const iso of validMembers) {
      const p = snapshot.proxies[iso];
      sumSec += p.a_sec;
      sumEco += p.a_eco;
      sumComp += p.composite;
      sumTension += p.hedgingTension;
    }

    const avgSec = sumSec / n;
    const avgEco = sumEco / n;
    const avgComposite = sumComp / n;
    const avgHedgingTension = sumTension / n;

    // Autonomy rises when a bloc avoids total lock-in to either core pole and sustains multi-axis hedging
    const rawAutonomy = 100 - Math.abs(avgComposite) * 0.65 + Math.min(25, avgHedgingTension * 0.35);
    const autonomyIndex = Math.max(0, Math.min(100, Number(rawAutonomy.toFixed(1))));

    let stance                                = "Balanced";
    if (avgHedgingTension >= 50 && Math.abs(avgComposite) < 40) {
      stance = "Strategic Hedging (Third Pole)";
    } else if (avgComposite >= 30) {
      stance = "Pro-A";
    } else if (avgComposite <= -30) {
      stance = "Pro-B";
    }

    return {
      id: bloc.id,
      name: bloc.name,
      color: bloc.color,
      memberCount: validMembers.length,
      members: validMembers,
      avgSec: Number(avgSec.toFixed(1)),
      avgEco: Number(avgEco.toFixed(1)),
      avgComposite: Number(avgComposite.toFixed(1)),
      avgHedgingTension: Number(avgHedgingTension.toFixed(1)),
      autonomyIndex,
      stance,
    };
  });
}

/**
 * Materialize a standalone ScenarioDefinition for a specific future branch
 * by keeping base events up to `forkFromEventId` and appending `branch.events`.
 *
 * The returned scenario can be fed directly into `evaluateScenarioAt`,
 * `SimulationSession`, or the web Playable Grand-Strategy Mode.
 */
export function buildBranchScenario(
  scenario                    ,
  branchId        
)                     {
  const branch = (scenario.branches ?? []).find((b) => b.id === branchId);
  if (!branch) {
    throw new Error(`Branch "${branchId}" not found in scenario "${scenario.id}".`);
  }

  const forkIdx = scenario.events.findIndex((e) => e.id === branch.forkFromEventId);
  const baseEvents =
    forkIdx >= 0 ? scenario.events.slice(0, forkIdx + 1) : [...scenario.events];

  const mergedEvents = [...baseEvents, ...branch.events].sort((a, b) =>
    a.date.localeCompare(b.date)
  );

  return {
    ...scenario,
    id: `${scenario.id}__${branch.id}`,
    name: `${scenario.name} · ${branch.name}`,
    description: branch.summary,
    events: mergedEvents,
  };
}

/**
 * Evaluate all future branches defined on a scenario and compute probability-weighted
 * expected trajectories, spread bounds, and multipolar regional bloc autonomy shifts.
 */
export function evaluateScenarioBranches(
  scenario                    ,
  options                    = {}
)                      {
  const branches = scenario.branches ?? [];
  if (branches.length === 0) {
    return {
      scenarioId: scenario.id,
      branchCount: 0,
      expectedFinalSpread: 0,
      expectedStrengthSpread: 0,
      expectedAbsA: 0,
      expectedAbsB: 0,
      spreadRange: { min: 0, max: 0 },
      branches: [],
    };
  }

  const results                           = [];
  let probSum = 0;

  for (const br of branches) {
    const branchScenario = buildBranchScenario(scenario, br.id);
    const timeline = evaluateFullTimeline(branchScenario, options);
    const finalSnapshot = timeline[timeline.length - 1];
    const finalSpread = finalSnapshot.totalAbsA - finalSnapshot.totalAbsB;
    const finalHedgingCount = Object.values(finalSnapshot.proxies).filter(
      (p) => !p.core && p.hedgingTension >= 55
    ).length;
    const regionalBlocs = evaluateRegionalBlocs(branchScenario, finalSnapshot);

    probSum += br.probability;
    results.push({
      branchId: br.id,
      name: br.name,
      probability: br.probability,
      color: br.color,
      summary: br.summary,
      forkFromEventId: br.forkFromEventId,
      timeline,
      finalSnapshot,
      finalSpread,
      finalHedgingCount,
      regionalBlocs,
    });
  }

  const norm = probSum > 0 ? probSum : 1;
  let expectedFinalSpread = 0;
  let expectedStrengthSpread = 0;
  let expectedAbsA = 0;
  let expectedAbsB = 0;
  let minSpread = Infinity;
  let maxSpread = -Infinity;

  for (const r of results) {
    const w = r.probability / norm;
    expectedFinalSpread += r.finalSpread * w;
    expectedStrengthSpread +=
      (r.finalSnapshot.totalStrengthA - r.finalSnapshot.totalStrengthB) * w;
    expectedAbsA += r.finalSnapshot.totalAbsA * w;
    expectedAbsB += r.finalSnapshot.totalAbsB * w;
    if (r.finalSpread < minSpread) minSpread = r.finalSpread;
    if (r.finalSpread > maxSpread) maxSpread = r.finalSpread;
  }

  return {
    scenarioId: scenario.id,
    branchCount: results.length,
    expectedFinalSpread: Number(expectedFinalSpread.toFixed(3)),
    expectedStrengthSpread: Number(expectedStrengthSpread.toFixed(3)),
    expectedAbsA: Number(expectedAbsA.toFixed(3)),
    expectedAbsB: Number(expectedAbsB.toFixed(3)),
    spreadRange: {
      min: Number(minSpread.toFixed(3)),
      max: Number(maxSpread.toFixed(3)),
    },
    branches: results,
  };
}
