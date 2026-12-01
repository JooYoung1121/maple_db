const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('../web/node_modules/typescript');
const source = fs.readFileSync(`${__dirname}/../web/data/huntExpReports.ts`, 'utf8');
const compiled = ts.transpileModule(source, {compilerOptions:{target:ts.ScriptTarget.ES2020,module:ts.ModuleKind.CommonJS}}).outputText;
const exported = {}; new Function('exports', compiled)(exported);
const {HUNT_EXP_REPORTS: rows, formatReportExp: format} = exported;
assert.equal(new Set(rows.map(r => r.id)).size, rows.length);
for (const r of rows) {
  assert.ok(r.min > 0 && (r.max === null || r.max >= r.min));
  assert.ok(r.source.startsWith('https://gall.dcinside.com/'));
  assert.ok(r.buffs && r.equipment && r.published);
}
assert.equal(format({min:23000,max:60000},60),'1,380,000~3,600,000');
assert.equal(format({min:9000,max:null,lowerBound:true},60),'540,000 이상');
// 쿠폰 제보를 기본 배율로 역산하지 않는다.
assert.equal(format(rows.find(r=>r.id==='theme-striker90'),60),'약 8,400,000');
console.log('Experience report provenance, ranges and hourly conversions passed');
