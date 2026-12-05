// Pinned upstream generated Kotlin fixtures are read outside the repository.
const {test}=require('node:test'),a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{replayScene,unpack}=require('./scene-replay.cjs');
const upstream=path.resolve(process.env.FACECLAW_REFERENCE,'../../..'),dir=process.env.FACECLAW_FIXTURE_DIR||path.join(upstream,'tests/fixtures/screen-recording');
const E=require(process.env.FACECLAW_REFERENCE),R=require(path.join(upstream,'tools/screen-recording-visualizer/recording.js'));
const read=name=>fs.readFileSync(path.join(dir,name),'utf8');
test('complete upstream opcode recording matches Kotlin expected pixels',()=>{
 const x=replayScene(read('opcodes.fcrec.jsonl')),g=JSON.parse(read('opcodes.expected.json'));a.equal(x.complete,true,JSON.stringify(x.issues));const w=g.width,h=g.height;
 for(const [side,key] of [[1,'leftScreen'],[2,'rightScreen']])a.deepEqual(x.screens[side].staged,unpack(Buffer.from(g[key],'base64'),w,h));
 for(const [side,t,key] of [[1,0,'left'],[1,100,'leftAt100ms'],[1,5000,'leftSettled'],[2,5000,'rightSettled']])a.deepEqual(x.screens[side].renderAt(t),unpack(Buffer.from(g[key],'base64'),w,h),key);
});
test('complete upstream session recording matches phone composite',async()=>{
 const raw=read('session.fcrec.jsonl'),x=replayScene(raw),rec=await R.load(new Uint8Array(Buffer.from(raw)));a.equal(x.complete,true,JSON.stringify(x.issues));const last=rec.screens.at(-1).pixels;for(const side of [1,2])a.deepEqual(x.screens[side].renderAt(3600000),unpack(last,rec.width,rec.height));
});
