const fs = require('fs'), vm = require('vm');
const { RRule } = require(process.argv[2]);
const data = JSON.parse(fs.readFileSync(process.argv[3]));
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const tally = { total: 0, allThree: 0, onlyJsDiffers: 0, jsAgreesRecur: 0, jsAgreesDateutil: 0, allDiffer: 0, jsError: 0, jsTimeout: 0 };
const diffs = [];
for (const c of data.cases) {
  tally.total++;
  const ctx = vm.createContext({ run: () => {
    const o = RRule.parseString(c.rule);
    o.dtstart = new Date(c.start + 'Z');
    return new RRule(o).all((d, i) => i < 40).map(d => d.toISOString().slice(0, 19));
  } });
  let js;
  try { js = vm.runInContext('run()', ctx, { timeout: 300 }); js = Array.from(js); }
  catch (e) {
    const kind = e.code === 'ERR_SCRIPT_EXECUTION_TIMEOUT' ? 'jsTimeout' : 'jsError';
    tally[kind]++; diffs.push({ kind, ...c, js: String(e.message).slice(0, 100) }); continue;
  }
  const r = eq(js, c.recur), d = eq(js, c.dateutil), rd = eq(c.recur, c.dateutil);
  let kind;
  if (r && rd) kind = 'allThree';
  else if (r) kind = 'jsAgreesRecur';
  else if (rd) kind = 'onlyJsDiffers';
  else if (d) kind = 'jsAgreesDateutil';
  else kind = 'allDiffer';
  tally[kind]++;
  if (!r) diffs.push({ kind, ...c, js });
}
console.log(JSON.stringify(tally), 'skipped-by-recur', data.skipped);
fs.writeFileSync(process.argv[4], JSON.stringify(diffs));
