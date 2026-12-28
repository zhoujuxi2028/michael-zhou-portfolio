import type { AdasEvent } from '../schema/events.ts';
import { createRng } from './prng.ts';
import { byTs, type GenResult } from './scenario-common.ts';
import { accScenario, ACC_PLAN } from './scenarios/acc.ts';
import { apaScenario, APA_PLAN } from './scenarios/apa.ts';
import { lkaScenario, LKA_PLAN } from './scenarios/lka.ts';

export type { GenResult, Label } from './scenario-common.ts';

export interface GenOptions { seed: number; scenarios: number; interleave?: boolean }

export const MIN_SCENARIOS = 8;

/** First scenarios keep the Phase 1 layout (even ACC, odd APA); later ones cycle ACC, APA, LKA. */
const PHASE1_SCENARIOS = 8;

/**
 * Slot in ACC_PLAN / APA_PLAN for scenario index `i`: the i-th ACC (even i) or APA (odd i) scenario
 * of the Phase 1 layout. Later scenarios get `null` (clean), so growing a plan cannot leak faults there.
 */
export function phase1PlanIndex(i: number): number | null {
  return i < PHASE1_SCENARIOS ? Math.floor(i / 2) : null;
}

export function generate(o: GenOptions): GenResult {
  if (!Number.isInteger(o.seed)) throw new RangeError('seed must be an integer');
  if (!Number.isInteger(o.scenarios) || o.scenarios < MIN_SCENARIOS) {
    throw new RangeError(`scenarios must be an integer >= ${MIN_SCENARIOS}`);
  }
  const events: AdasEvent[] = [];
  const labels: GenResult['labels'] = [];
  for (let i = 0; i < o.scenarios; i++) {
    const id = `S${String(i + 1).padStart(3, '0')}`;
    const rng = createRng((o.seed + Math.imul(i + 1, 0x9e3779b9)) >>> 0);
    const kind = i < PHASE1_SCENARIOS ? (i % 2 === 0 ? 'ACC' : 'APA') : (['ACC', 'APA', 'LKA'] as const)[(i - PHASE1_SCENARIOS) % 3];
    const slot = phase1PlanIndex(i);
    const sc = kind === 'ACC'
      ? accScenario(id, rng, slot === null ? null : ACC_PLAN[slot] ?? null)
      : kind === 'APA'
        ? apaScenario(id, rng, slot === null ? null : APA_PLAN[slot] ?? null)
        : lkaScenario(id, rng, LKA_PLAN[Math.floor((i - PHASE1_SCENARIOS) / 3)] ?? null);
    for (const e of byTs(sc.events)) events.push(e);
    labels.push(...sc.labels);
  }
  return { events: o.interleave ? byTs(events) : events, labels };
}
