import type { AdasEvent } from '../schema/events.ts';

export interface Label { scenarioId: string; ruleId: string; startTs: number; endTs: number }
export interface GenResult { events: AdasEvent[]; labels: Label[] }

/** Fault injection slots shared by the scenario builders (ms). */
export const SLOT_A = 15000;
export const SLOT_B = 40000;

export const round2 = (x: number) => Math.round(x * 100) / 100;

export const byTs = (es: readonly AdasEvent[]) => [...es].sort((a, b) => a.ts - b.ts);
