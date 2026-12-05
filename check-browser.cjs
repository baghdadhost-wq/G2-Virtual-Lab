const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const core = fs.readFileSync('core.js','utf8');
const index = fs.readFileSync('index.html','utf8');
const standalone = fs.readFileSync('standalone.html','utf8');
assert.equal(standalone,index.replace('<script src="core.js"></script>', '<script>'+core+'</script>'));
for (const html of [index, standalone]) {
  for (const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) new vm.Script(match[1]);
}
console.log('Browser script syntax and standalone bundle verified');
