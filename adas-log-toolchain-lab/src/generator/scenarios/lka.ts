import { ev, scenarioEnd, type AdasEvent, type LkaState } from '../../schema/events.ts';
import type { Rng } from '../prng.ts';
import { SLOT_A, SLOT_B, round2, type GenResult, type Label } from '../scenario-common.ts';

const LANE_MS = 100;
const LKA_END_MS = 60000;

export type LkaFault = 'LKA-01' | 'LKA-02';

export const LKA_PLAN: readonly (readonly [LkaFault, LkaFault])[] = [
  ['LKA-01', 'LKA-02'],
  ['LKA-02', 'LKA-01'],
];

export function lkaScenario(id: string, rng: Rng, faults: readonly [LkaFault, LkaFault] | null): GenResult {
  const events: AdasEvent[] = [];
  const labels: Label[] = [];
  const label = (ruleId: string, startTs: number, endTs: number) => labels.push({ scenarioId: id, ruleId, startTs, endTs });
  const state = (ts: number, from: LkaState, to: LkaState) => {
    events.push(ev('LKA/STATE', ts, id, { from, to }));
    events.push(ev('HMI/DISPLAY', ts + rng.int(50, 150), id, { feature: 'LKA', item: 'STATE', value: to }));
  };
  const signal = (ts: number, side: 'LEFT' | 'RIGHT' | 'OFF') => events.push(ev('VEH/TURN_SIGNAL', ts, id, { side }));
  const unavailable = (ts: number) =>
    events.push(ev('HMI/DISPLAY', ts, id, { feature: 'LKA', item: 'UNAVAILABLE', value: 'SHOWN' }));

  // Clean script: normal turn signal use with gentle steering, a short (<= 500 ms) lane loss,
  // and a long lane loss that is properly indicated.
  state(0, 'OFF', 'STANDBY');
  state(1000, 'STANDBY', 'ACTIVE');
  signal(22000, 'LEFT');
  signal(24000, 'OFF');
  const lowLane = new Set<number>();
  const strongSteer = new Set<number>();
  const loss = (from: number, to: number) => {
    for (let t = from; t <= to; t += LANE_MS) lowLane.add(t);
  };
  loss(28000, 28400);
  loss(48000, 49000);
  unavailable(48000 + rng.int(300, 500));
  state(58000, 'ACTIVE', 'STANDBY');

  // Fault injections: each triggers only its target rule.
  const inject = (f: LkaFault, s: number) => {
    if (f === 'LKA-01') {
      signal(s - 500, 'LEFT');
      signal(s + 1500, 'OFF');
      for (let t = s; t <= s + 500; t += LANE_MS) strongSteer.add(t);
      label('LKA-01', s, s + 500);
    } else {
      loss(s, s + 1000);
      label('LKA-02', s, s + 800);
    }
  };
  if (faults) {
    inject(faults[0], SLOT_A);
    inject(faults[1], SLOT_B);
  }

  for (let t = 0; t < LKA_END_MS; t += LANE_MS) {
    const low = lowLane.has(t);
    events.push(ev('LKA/LANE', t, id, {
      leftConf: low ? round2(rng.range(0.1, 0.3)) : round2(rng.range(0.8, 1)),
      rightConf: round2(rng.range(0.8, 1)),
      offset: round2(rng.range(-0.3, 0.3)),
    }));
    const torque = strongSteer.has(t) ? round2(rng.range(0.8, 1.2)) : round2(rng.range(-0.3, 0.3));
    events.push(ev('LKA/STEER', t, id, { torque }));
  }
  events.push(scenarioEnd(id, LKA_END_MS));
  return { events, labels };
}
