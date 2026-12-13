// Run with Node.js in a development environment; not needed on Kali at runtime.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const p = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(__dirname, 'package/contents/ui/Interaction.js'), 'utf8'), p);
const s = (overrides = {}) => ({overCompact:false, overPopup:false, visible:false, closing:false, pinned:false, manualClosing:false, fallbackOpen:false, unavailable:false, suppressed:false, ...overrides});
const cases = [
 ['hover opens closed notch', p.canHoverOpen(s({overCompact:true})), true],
 ['no hover means no open', p.canHoverOpen(s()), false],
 ['manual dismissal suppresses hover', p.canHoverOpen(s({overCompact:true,suppressed:true})), false],
 ['no duplicate open', p.canHoverOpen(s({overCompact:true,visible:true})), false],
 ['hover does not open standard fallback', p.canHoverOpen(s({overCompact:true,unavailable:true})), false],
 ['hover does not interrupt fallback', p.canHoverOpen(s({overCompact:true,fallbackOpen:true})), false],
 ['leaving both surfaces allows close', p.canAutoClose(s({visible:true})), true],
 ['crossing from panel to popup prevents close on timer expiry', p.canAutoClose(s({visible:true,overPopup:true})), false],
 ['hovering compact prevents close', p.canAutoClose(s({visible:true,overCompact:true})), false],
 ['pinned survives mouse departure', p.canAutoClose(s({visible:true,pinned:true})), false],
 ['already closing does not start another close', p.canAutoClose(s({visible:true,closing:true})), false],
 ['automatic close may reverse on reentry', p.canReenter(s({visible:true,closing:true})), true],
 ['manual close does not reverse', p.canReenter(s({visible:true,closing:true,manualClosing:true})), false],
 ['suppressed reentry does not reopen', p.canReenter(s({visible:true,closing:true,suppressed:true})), false],
 ['click opens pinned', p.clickAction(s(), false), 'open-pinned'],
 ['click pins hovering popup', p.clickAction(s({visible:true}),false), 'pin'],
 ['click dismisses pinned popup', p.clickAction(s({visible:true,pinned:true}),false), 'dismiss'],
 ['click reverses closing and pins', p.clickAction(s({visible:true,closing:true}),false), 'open-pinned'],
 ['shift click retains fallback', p.clickAction(s({visible:true,pinned:true}),true), 'fallback-toggle'],
 ['unsupported custom popup uses fallback on click', p.clickAction(s({unavailable:true}),false), 'open-fallback'],
 ['click closes fallback', p.clickAction(s({fallbackOpen:true}),false), 'close-fallback']
];
for (const [label, actual, expected] of cases) {
 assert.equal(actual, expected, label);
 console.log('PASS: ' + label);
}
