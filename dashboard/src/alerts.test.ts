import { describe, it, expect } from 'vitest';
import { filterAlerts, AlertEvent, AlertFilter } from './api';

const makeAlert = (timestamp: number, soundClass: string): AlertEvent => ({
  id: `evt-${timestamp}`,
  timestamp,
  peak_db: 80,
  duration_minutes: 10,
  threshold_config: 75,
  sound_class: soundClass
});

describe('filterAlerts', () => {
  const alerts: AlertEvent[] = [
    makeAlert(new Date('2026-07-29T08:30:00').getTime() / 1000, 'crate_banging'),
    makeAlert(new Date('2026-07-29T14:00:00').getTime() / 1000, 'talking'),
    makeAlert(new Date('2026-07-29T22:15:00').getTime() / 1000, 'unknown'),
  ];

  it('returns all alerts when filter is empty', () => {
    const filter: AlertFilter = { soundClass: null, timeStart: null, timeEnd: null };
    expect(filterAlerts(alerts, filter)).toHaveLength(3);
  });

  it('filters by Sound Class', () => {
    const filter: AlertFilter = { soundClass: 'crate_banging', timeStart: null, timeEnd: null };
    const result = filterAlerts(alerts, filter);
    expect(result).toHaveLength(1);
    expect(result[0].sound_class).toBe('crate_banging');
  });

  it('filters by time-of-day start', () => {
    const filter: AlertFilter = { soundClass: null, timeStart: '12:00', timeEnd: null };
    const result = filterAlerts(alerts, filter);
    expect(result).toHaveLength(2);
    expect(result.map(a => a.sound_class)).toEqual(['talking', 'unknown']);
  });

  it('filters by time-of-day end', () => {
    const filter: AlertFilter = { soundClass: null, timeStart: null, timeEnd: '12:00' };
    const result = filterAlerts(alerts, filter);
    expect(result).toHaveLength(1);
    expect(result[0].sound_class).toBe('crate_banging');
  });

  it('filters by Sound Class and time-of-day together', () => {
    const filter: AlertFilter = { soundClass: 'unknown', timeStart: '20:00', timeEnd: '23:59' };
    const result = filterAlerts(alerts, filter);
    expect(result).toHaveLength(1);
    expect(result[0].sound_class).toBe('unknown');
  });
});
