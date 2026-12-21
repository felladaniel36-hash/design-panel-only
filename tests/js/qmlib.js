// Load a QML .pragma library file into a plain object for node --test.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

function loadQmlLib(name) {
  const file = path.join(__dirname, '..', '..', 'design_editor', name);
  const src = fs.readFileSync(file, 'utf8').replace(/^\.pragma\s+library.*$/m, '');
  const ctx = { Math, JSON, Number, String, Array, Object, Boolean, isNaN, parseFloat, parseInt };
  vm.createContext(ctx);
  vm.runInContext(src, ctx, { filename: name });
  return ctx;   // top-level function declarations become ctx globals
}
module.exports = { loadQmlLib };
