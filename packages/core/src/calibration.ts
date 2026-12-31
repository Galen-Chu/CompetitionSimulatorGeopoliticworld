import type {
  CalibrationResult,
  CalibrationScenarioConfig,
  CalibrationWeightUpdate,
} from "./types.ts";

export interface CalibrationOptions {
  /** Learning rate eta controlling per-cycle weight adjustment speed (default 0.20). */
  learningRate?: number;
  /** Minimum allowed event-category multiplier (default 0.70). */
  minWeight?: number;
  /** Maximum allowed event-category multiplier (default 1.30). */
  maxWeight?: number;
}

/**
 * Posterior Hard-Data Meta-Calibration Loop (v1.0).
 *
 * Compares accumulated news-predicted drift (ΔN_pred) against newly released
 * hard-data structural observations (B_obs - B_0), then computes bounded
 * directional weight updates w'_cat so future news scoring self-corrects.
 */
export function runMetaCalibration(
  config: CalibrationScenarioConfig,
  bObsOverride?: number,
  options: CalibrationOptions = {}
): CalibrationResult {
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

  const updates: CalibrationWeightUpdate[] = config.items.map((item) => {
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
