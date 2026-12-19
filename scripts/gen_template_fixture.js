// Generate tests/fixtures/templates_fixture.json from design_editor/templates.js.
//
// Each catalog template is materialized (legacy pixel layout) at desktop (1440)
// and phone (390) widths, then converted to canonical project nodes: uids,
// parentUid links, normalized [0,1] boxes on an artboard exactly the template's
// height, with the template's own fields kept. This approximates
// Panel.addTemplate at the origin. It omits the companion icon/background nodes
// that the QML inserts, so it is a fixture for renderer coverage, not a copy of
// the editor's output.
//
// usage: node scripts/gen_template_fixture.js
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.resolve(__dirname, '..');
const src = fs.readFileSync(path.join(root, 'design_editor', 'templates.js'), 'utf8')
    .replace('.pragma library', '');
const ctx = {};
vm.createContext(ctx);
vm.runInContext(src + '\n;this.__materialize = materialize; this.__catalog = catalog;', ctx);

function canonicalize(layout, width, id) {
    const H = Math.max(1, layout.height || Math.max(...layout.nodes.map(n => n.y + n.h)));
    const uids = layout.nodes.map((_, i) => `${id}-${width}-${i + 1}`);
    const nodes = layout.nodes.map((n, i) => {
        const o = Object.assign({}, n, {
            uid: uids[i],
            label: i === 0 ? id : (n.caption || n.semantic || n.kind),
            groupUid: '',
            parentUid: n.parent >= 0 ? uids[n.parent] : '',
            templateNode: true,
            templateUid: uids[0],
            sx: n.x / width, sy: n.y / H, sw: n.w / width, sh: n.h / H,
        });
        delete o.x; delete o.y; delete o.w; delete o.h; delete o.parent;
        if (n.handoff) { o.handoff = Object.assign({}, n.handoff); o.handoffJson = JSON.stringify(n.handoff); }
        return o;
    });
    return { height: H, nodes };
}

const fixtures = [];
for (const [group, id, label] of ctx.__catalog) {
    for (const width of [1440, 390]) {
        const layout = ctx.__materialize(id, width, width < 600);
        if (!layout.nodes || !layout.nodes.length) continue;
        const page = canonicalize(layout, width, id);
        fixtures.push({ group, id, label, width, height: page.height, nodes: page.nodes });
    }
}
const out = path.join(root, 'tests', 'fixtures', 'templates_fixture.json');
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(fixtures, null, 1) + '\n');
console.log('wrote', fixtures.length, 'fixtures');
