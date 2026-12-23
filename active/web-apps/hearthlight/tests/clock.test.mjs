import test from 'node:test';
import assert from 'node:assert/strict';
import {
  PERIODS,
  SEASONS,
  formatClockTime,
  getClockContext,
  periodForHour,
  seasonalGreetings,
  seasonForMonth,
} from '../lib/clock.js';

test('seasonForMonth maps all twelve months to meteorological seasons', () => {
  const expected = [
    'winter', 'winter', 'spring', 'spring', 'spring',
    'summer', 'summer', 'summer', 'autumn', 'autumn',
    'autumn', 'winter',
  ];
  expected.forEach((season, month) => assert.equal(seasonForMonth(month), season, `month ${month}`));
});

test('periodForHour covers every hour with the documented boundaries', () => {
  const cases = [
    [0, 'night'], [4, 'night'], [5, 'dawn'], [6, 'dawn'], [7, 'morning'],
    [11, 'morning'], [12, 'afternoon'], [16, 'afternoon'], [17, 'dusk'],
    [19, 'dusk'], [20, 'night'], [23, 'night'],
  ];
  for (const [hour, period] of cases) assert.equal(periodForHour(hour), period, `hour ${hour}`);
  for (let hour = 0; hour < 24; hour += 1) assert.ok(PERIODS[periodForHour(hour)]);
});

test('formatClockTime uses a readable 12-hour clock', () => {
  assert.equal(formatClockTime(new Date(2026, 0, 1, 0, 5)), '12:05 AM');
  assert.equal(formatClockTime(new Date(2026, 0, 1, 9, 7)), '9:07 AM');
  assert.equal(formatClockTime(new Date(2026, 0, 1, 12, 0)), '12:00 PM');
  assert.equal(formatClockTime(new Date(2026, 0, 1, 14, 5)), '2:05 PM');
  assert.equal(formatClockTime(new Date(2026, 0, 1, 23, 59)), '11:59 PM');
});

test('getClockContext describes a winter afternoon', () => {
  const context = getClockContext(new Date(2026, 11, 23, 14, 5));
  assert.equal(context.season, 'winter');
  assert.equal(context.seasonLabel, 'Winter');
  assert.equal(context.seasonIcon, SEASONS.winter.icon);
  assert.equal(context.period, 'afternoon');
  assert.equal(context.periodLabel, 'afternoon');
  assert.equal(context.theme, 'day');
  assert.equal(context.timeLabel, '2:05 PM');
  assert.equal(context.eyebrow, 'Winter afternoon · 2:05 PM · kettle warm');
});

test('dusk and night ask for lamplight; dawn, morning, and afternoon ask for daylight', () => {
  const at = (hour) => getClockContext(new Date(2026, 6, 4, hour, 30));
  assert.equal(at(6).theme, 'day');
  assert.equal(at(9).theme, 'day');
  assert.equal(at(15).theme, 'day');
  assert.equal(at(18).theme, 'night');
  assert.equal(at(22).theme, 'night');
  assert.equal(at(3).theme, 'night');
  assert.equal(at(18).season, 'summer');
  assert.equal(at(18).periodLabel, 'dusk');
});

test('seasonal greetings include time-of-day and season lines', () => {
  const context = getClockContext(new Date(2026, 9, 12, 19, 15));
  assert.equal(context.season, 'autumn');
  assert.equal(context.period, 'dusk');
  const lines = seasonalGreetings(context);
  assert.ok(lines.some((line) => /lamp/i.test(line)));
  assert.ok(lines.some((line) => /leaves/i.test(line)));
  assert.deepEqual(seasonalGreetings(null), []);
});
