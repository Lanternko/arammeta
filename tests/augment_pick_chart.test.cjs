const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync('scripts/templates/site.js', 'utf8');
const start = source.indexOf('    function buildAugSlotStrip(');
const end = source.indexOf('\n    }', start);
const context = vm.createContext({
    DATA: { augs: {} }, AUG_SLOT_DEV_FULL: 5,
    augSlotCells: entry => entry.cells, pickLang: (_, en) => en,
    pct: n => n + '%', signed: String, fmtInt: String, escHtml: String,
    wrToneTier: () => 'neutral',
});
vm.runInContext(source.slice(start, end + 6), context);
const render = cells => context.buildAugSlotStrip({cells}, false, {tile:true});
const point = {wr: 57, dev: 2, lift: 1, g: 900};
assert.equal(render([null, null, null, null]), '');
const gap = render([point, null, point, null]);
assert.doesNotMatch(gap, /aug-curve-(area|line)/);
assert.match(gap, /Pick 2: N\/A/);
const mixed = render([point, {...point, prev: 1}, null, {...point, coarse: true, wr: 99}]);
assert.match(mixed, /aug-curve-area/);
assert.match(mixed, /aug-curve-line/);
assert.match(mixed, /Pick 4: Thin sample/);
assert.doesNotMatch(mixed, /99%/);
assert.match(mixed, /57%\*/);
assert.match(mixed, /includes last patch/);
