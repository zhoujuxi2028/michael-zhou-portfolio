import { ev, scenarioEnd, type AccState, type AdasEvent } from '../../schema/events.ts';
import { acc01 } from '../../rules/acc-01.ts';
import type { Rng } from '../prng.ts';
import { SLOT_A, SLOT_B, round2, type GenResult, type Label } from '../scenario-common.ts';

const ACC_END_MS = 60000;
const TRACK_MS = 50;

export type AccFault = 'ACC-01' | 'ACC-02' | 'HMI-01-wrong' | 'HMI-01-missing' | 'HMI-02-late' | 'HMI-02-missing';

export const ACC_PLAN: readonly (readonly [AccFault, AccFault])[] = [
  ['ACC-01', 'ACC-02'],
  ['HMI-01-wrong', 'HMI-02-late'],
  ['ACC-01', 'HMI-01-missing'],
  ['ACC-02', 'HMI-02-missing'],
];

export function accScenario(id: string, rng: Rng, faults: readonly [AccFault, AccFault] | null): GenResult {
  const events: AdasEvent[] = [];
  const labels: Label[] = [];
  const label = (ruleId: string, startTs: number, endTs: number) => labels.push({ scenarioId: id, ruleId, startTs, endTs });
  const display = (ts: number, value: string) =>
    events.push(ev('HMI/DISPLAY', ts, id, { feature: 'ACC', item: 'STATE', value }));
  const state = (ts: number, from: AccState, to: AccState, reason: string, shown: 'ok' | 'none' = 'ok') => {
    events.push(ev('ACC/STATE', ts, id, { from, to, reason }));
    if (shown === 'ok') display(ts + rng.int(50, 150), to);
  };
  const brake = (ts: number, pressed: boolean) => events.push(ev('ACC/BRAKE_PEDAL', ts, id, { pressed }));
  const takeover = (ts: number, showAt: number | null) => {
    events.push(ev('ACC/TAKEOVER_REQUEST', ts, id, { reason: 'sensor_degraded' }));
    if (showAt !== null) events.push(ev('HMI/DISPLAY', showAt, id, { feature: 'ACC', item: 'TAKEOVER', value: 'SHOWN' }));
  };

  // Clean script.
  state(0, 'OFF', 'STANDBY', 'driver_on');
  state(1000, 'STANDBY', 'ACTIVE', 'driver_set');
  brake(28000, true);
  state(28100, 'ACTIVE', 'STANDBY', 'brake');
  brake(28600, false);
  state(30000, 'STANDBY', 'ACTIVE', 'resume');
  takeover(50000, 50000 + rng.int(50, 150));
  state(58000, 'ACTIVE', 'STANDBY', 'driver_off');

  // Fault injections: each triggers only its target rule.
  const tooClose = new Set<number>();
  const inject = (f: AccFault, s: number) => {
    switch (f) {
      case 'ACC-01':
        for (let t = s; t <= s + 1000; t += TRACK_MS) tooClose.add(t);
        label('ACC-01', s, s + 1000);
        break;
      case 'ACC-02':
        brake(s, true);
        state(s + 500, 'ACTIVE', 'STANDBY', 'late_exit');
        brake(s + 700, false);
        state(s + 2000, 'STANDBY', 'ACTIVE', 'resume');
        label('ACC-02', s, s + 200);
        break;
      case 'HMI-01-wrong':
        state(s, 'ACTIVE', 'OVERRIDE', 'driver_accel', 'none');
        display(s + 100, 'ACTIVE');
        state(s + 1500, 'OVERRIDE', 'ACTIVE', 'accel_release');
        label('HMI-01', s, s + 300);
        break;
      case 'HMI-01-missing':
        state(s, 'ACTIVE', 'OVERRIDE', 'driver_accel', 'none');
        state(s + 1500, 'OVERRIDE', 'ACTIVE', 'accel_release');
        label('HMI-01', s, s + 300);
        break;
      case 'HMI-02-late':
        takeover(s, s + 450);
        label('HMI-02', s, s + 200);
        break;
      case 'HMI-02-missing':
        takeover(s, null);
        label('HMI-02', s, s + 200);
        break;
    }
  };
  if (faults) {
    inject(faults[0], SLOT_A);
    inject(faults[1], SLOT_B);
  }

  const v0 = rng.range(15, 25);
  for (let t = 0; t < ACC_END_MS; t += TRACK_MS) {
    const egoSpeed = round2(v0 + rng.range(-0.2, 0.2));
    const threshold = Math.max(acc01.defaults.minGapM, egoSpeed * acc01.defaults.timeGapS);
    const leadDistance = tooClose.has(t) ? round2(threshold - 1.5) : round2(threshold + 8 + rng.range(0, 2));
    events.push(ev('ACC/TRACK', t, id, { egoSpeed, setSpeed: round2(v0 + 2), leadDistance, leadRelSpeed: round2(rng.range(-0.5, 0.5)) }));
  }
  events.push(scenarioEnd(id, ACC_END_MS));
  return { events, labels };
}
