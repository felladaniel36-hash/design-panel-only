// Regenerate design_editor/node_defaults.py from tools.js defaults.
// Run: node scripts/gen_node_defaults.js
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const src = fs.readFileSync(path.join(root, 'design_editor/tools.js'), 'utf8');
const match = src.match(/var defaults = (\{.*?\});/s);
if (!match) {
  throw new Error('defaults object not found in tools.js');
}
const obj = eval('(' + match[1] + ')');

const header = [
  '"""Default node field values, mirroring the tools.js defaults object.',
  '',
  'The QML canvas guarantees these via Tools.copy(); project files written by',
  'older versions (or by hand) do not. The exporters and the live preview apply',
  'with_defaults() so a minimal node renders identically to a canvas node',
  'instead of raising a KeyError.',
  '',
  'Keep this table in sync with tools.js: tests/test_node_defaults.py compares',
  'the two.',
  '"""',
  'from __future__ import annotations',
  '',
  'from typing import Any',
  '',
  'DEFAULTS: dict[str, Any] = {',
].join('\n');

const lines = Object.entries(obj).map(([key, value]) => {
  let literal;
  if (typeof value === 'string') {
    literal = "'" + value.replace(/\\/g, '\\\\').replace(/'/g, "\\'") + "'";
  } else if (value === true) {
    literal = 'True';
  } else if (value === false) {
    literal = 'False';
  } else if (value === null) {
    literal = 'None';
  } else if (typeof value === 'object') {
    literal = JSON.stringify(value);
  } else {
    literal = String(value);
  }
  return '    ' + JSON.stringify(key) + ': ' + literal + ',';
});

const footer = [
  '}',
  '',
  '',
  'def with_defaults(node: dict) -> dict:',
  '    """A copy of node with every missing default filled in.',
  '',
  '    Existing values win, including explicit False / 0 / "".',
  '    """',
  '    out = dict(DEFAULTS)',
  '    for key, value in node.items():',
  '        out[key] = value',
  '    return out',
  '',
].join('\n');

fs.writeFileSync(path.join(root, 'design_editor/node_defaults.py'),
                 header + lines.join('\n') + footer);
console.log('wrote design_editor/node_defaults.py with ' + lines.length + ' defaults');
