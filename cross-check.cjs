'use strict';
// Test an explicit checkout, never download or execute code from a mutable branch.
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const root=__dirname,need=(v,m)=>{if(!v)throw Error(m)};
const [checkout,expected,fixtures,wire]=process.argv.slice(2);
need(checkout&&/^[a-f0-9]{40}$/.test(expected||''),'usage: node cross-check.cjs CHECKOUT SHA [FRESH_FIXTURE_DIR WIRE_JSON]');
const repo=fs.realpathSync(checkout);
const actual=cp.execFileSync('git',['-C',repo,'rev-parse','HEAD'],{encoding:'utf8'}).trim();
need(actual===expected,'peer revision mismatch');
need(Boolean(fixtures)===Boolean(wire),'fresh fixture and wire evidence must be supplied together');
if(fixtures){
 const compiled=path.dirname(fs.realpathSync(process.env.FACECLAW_RTL_MODULE));
 process.env.FACECLAW_TELEPROMPTER_MODULE=path.join(compiled,'../apps/teleprompter/script-layout.js');
 for(const key of ['FACECLAW_RTL_MODULE','FACECLAW_WRAP_MODULE','FACECLAW_TELEPROMPTER_MODULE']){
  need(process.env[key],'fresh qualification requires '+key);
  const file=fs.realpathSync(process.env[key]);
  const relative=path.relative(repo,file);
  need(relative&&!relative.startsWith('..'+path.sep)&&relative!=='..'&&!path.isAbsolute(relative)&&fs.statSync(file).isFile(),'compiled module must be inside the exact peer checkout: '+key);
 }
}
const ref=path.join(repo,'tools/screen-recording-visualizer/emulator.js');
const env={...process.env,FACECLAW_REFERENCE:ref,FACECLAW_PEER:repo,FACECLAW_FIXTURE_DIR:fixtures?fs.realpathSync(fixtures):path.join(repo,'tests/fixtures/screen-recording'),FACECLAW_WIRE_FIXTURE:wire?fs.realpathSync(wire):''};
for(const file of ['opcodes.fcrec.jsonl','opcodes.expected.json','session.fcrec.jsonl'])need(fs.statSync(path.join(env.FACECLAW_FIXTURE_DIR,file)).size<=16*1024*1024,'fixture too large');
console.log(JSON.stringify({peer:actual,scope:fixtures?'fresh Kotlin recordings and wire packets':'committed recordings and source constants',hardware:false}));
const run=cp.spawnSync(process.execPath,['--test','reference-pixels.test.cjs','reference-recordings.test.cjs','cross-contract.test.cjs','arabic-contract.test.cjs'],{cwd:root,env,stdio:'inherit'});
if(run.error)throw run.error;
process.exitCode=run.status===0?0:1;
