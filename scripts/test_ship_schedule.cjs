// 배 시간표 KST 계산 검증: node scripts/test_ship_schedule.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('../web/node_modules/typescript');
const source = fs.readFileSync(`${__dirname}/../web/lib/shipSchedule.ts`, 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.CommonJS } }).outputText;
const m = {}; new Function('exports', compiled)(m);

// 2026-12-04 14:07:30 KST = 05:07:30 UTC
const now = Date.UTC(2026, 11, 4, 5, 7, 30);
const deps = m.nextDepartures(15, now, 0, 3);
assert.deepEqual(deps.map((d) => m.formatKstClock(d.at)), ['14:15', '14:30', '14:45']);
assert.equal(deps[0].secondsLeft, 7 * 60 + 30);

// 사용자 PC 시간대와 무관 — epoch 기준이므로 같은 결과 (KST 자정 경계 넘기기)
const late = Date.UTC(2026, 11, 4, 14, 55, 0); // 23:55 KST
assert.deepEqual(m.nextDepartures(10, late, 0, 2).map((d) => m.formatKstClock(d.at)), ['00:00', '00:10']);

// 정확히 출발 시각이면 다음 회차
const exact = Date.UTC(2026, 11, 4, 5, 15, 0);
assert.equal(m.formatKstClock(m.nextDepartures(15, exact)[0].at), '14:30');

// 게임 시계가 20초 빠르면(offset +20) 남은 시간이 20초 줄고, 표시 시각은 게임 시계 기준
const off = m.nextDepartures(15, now, 20, 1)[0];
assert.equal(off.secondsLeft, 7 * 60 + 10);
assert.equal(m.formatKstClock(off.at, 20), '14:15');

assert.equal(m.formatCountdown(65), '1:05');
console.log('Ship schedule KST departures, offset and countdown passed');
