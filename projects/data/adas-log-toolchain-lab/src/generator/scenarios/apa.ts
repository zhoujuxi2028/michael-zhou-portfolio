import { ev, scenarioEnd, type AdasEvent, type ApaStep } from '../../schema/events.ts';
import type { Rng } from '../prng.ts';
import { round2, type GenResult } from '../scenario-common.ts';

const OBSTACLE_MS = 100;

export type ApaFault = 'APA-01' | 'APA-02-timeout' | 'APA-02-unfinished';

export const APA_PLAN: readonly ApaFault[] = ['APA-01', 'APA-01', 'APA-02-timeout', 'APA-02-unfinished'];

export function apaScenario(id: string, rng: Rng, fault: ApaFault | null): GenResult {
  const events: AdasEvent[] = [];
  const labels: GenResult['labels'] = [];
  const step = (ts: number, s: ApaStep, reason: string) => {
    events.push(ev('APA/STEP', ts, id, { step: s, reason }));
    events.push(ev('HMI/DISPLAY', ts + rng.int(50, 150), id, { feature: 'APA', item: 'STATE', value: s }));
  };

  step(0, 'SEARCHING', 'driver_request');
  step(3000, 'SLOT_SELECTED', 'slot_found');
  const start = 4000;
  step(start, 'MANEUVERING', 'start');

  let stop: number;
  let terminal: ApaStep | null = 'COMPLETED';
  const tooClose = new Set<number>();
  switch (fault) {
    case 'APA-01':
      for (let t = 14000; t <= 14400; t += OBSTACLE_MS) tooClose.add(t);
      stop = 14450;
      terminal = 'ABORTED';
      labels.push({ scenarioId: id, ruleId: 'APA-01', startTs: 14000, endTs: 14200 });
      break;
    case 'APA-02-timeout':
      stop = 69000;
      labels.push({ scenarioId: id, ruleId: 'APA-02', startTs: start, endTs: start + 60000 });
      break;
    case 'APA-02-unfinished':
      stop = 30000;
      terminal = null;
      labels.push({ scenarioId: id, ruleId: 'APA-02', startTs: start, endTs: stop });
      break;
    default:
      stop = start + rng.int(200, 400) * OBSTACLE_MS;
  }

  for (let t = start; t < stop; t += OBSTACLE_MS) {
    events.push(ev('APA/OBSTACLE', t, id, { minDistance: tooClose.has(t) ? 0.2 : round2(0.8 + rng.range(0, 1)) }));
  }
  if (terminal) step(stop, terminal, terminal === 'ABORTED' ? 'obstacle' : 'parked');
  events.push(scenarioEnd(id, terminal ? stop + 2000 : stop));
  return { events, labels };
}
