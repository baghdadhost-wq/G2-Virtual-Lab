'use strict';
const {test}=require('node:test'),a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{encode,Receiver}=require('./protocol.cjs'),{CompressedReceiver}=require('./compression.cjs');
const root=process.env.FACECLAW_PEER,wire=process.env.FACECLAW_WIRE_FIXTURE;
const kotlin=name=>fs.readFileSync(path.join(root,'native/kotlin/shared/src/commonMain/kotlin/com/faceclaw/app/g2protocol',name),'utf8');
const constants=(source,expected)=>{for(const [key,n] of Object.entries(expected)){const m=source.match(new RegExp('\\bconst val '+key+'\\s*=\\s*(0x[0-9a-fA-F]+|[0-9]+)\\b'));a.ok(m,'missing constant '+key);a.equal(Number(m[1]),n,key)}};
test('Faceclaw Kotlin transport and renderer IDs match independent lab',()=>{constants(kotlin('CfwTransport.kt'),{SID:240,BOTH:3,MAX_MESSAGE:65535,COMPRESSED:4,RESET_CONTEXT:8});constants(kotlin('CfwMessageType.kt'),{CFW_MSG_UPLOAD_RESOURCE:21,CFW_MSG_EVICT_RESOURCE:22,CFW_MSG_DRAW_CALLS:26,CFW_MSG_SET_ROOT_DISPLAY_LIST:27,CFW_MSG_PRESENT:28,CFW_MSG_CREATE_SURFACE:29,CFW_MSG_TYPE_MASK:127});constants(kotlin('DrawProtocol.kt'),{SCREEN:65535,CURRENT:65534})});
function hex(s){a.ok(typeof s==='string'&&s.length%2===0&&/^[0-9a-f]*$/.test(s)&&s.length<=131070,'invalid hex');return Uint8Array.from(Buffer.from(s,'hex'))}
test('fresh Kotlin packet vectors: exact uncompressed envelope and persistent decompression',{skip:!wire},()=>{
 a.ok(fs.statSync(wire).size<=1024*1024,'wire fixture too large');const d=JSON.parse(fs.readFileSync(wire,'utf8'));a.equal(d.schema,'faceclaw-cross-wire/1');a.equal(d.records.length,8);
 const rx=new CompressedReceiver();let lastMask=0;
 for(const [i,v] of d.records.entries()){const body=hex(v.body);a.ok([1,2,3].includes(v.mask));a.ok([23,247,517].includes(v.mtu));a.ok(Number.isInteger(v.stream)&&v.stream>=0&&v.stream<=255);const raw=v.raw.map(hex),compressed=v.compressed.map(hex);
 a.deepEqual(raw,encode(body,v.mask,v.stream,v.mtu),'framing vector '+i);const plain=new Receiver();let x=null;for(const p of raw){a.equal(x,null);x=plain.ingest(p)}a.deepEqual(x,{mask:v.mask,body});
 const meta=new Receiver({raw:true});let m=null,y=null;for(const p of compressed){a.equal(y,null);m=meta.ingest(p);y=rx.ingest(p)}a.ok(m);a.equal(m.flags&3,v.mask);a.equal(Boolean(m.flags&8),v.mask!==lastMask,'compression reset vector '+i);a.deepEqual(y,{mask:v.mask,body});lastMask=v.mask;
 }
});

test('fresh Kotlin companion ACK policy matches independent reference',{skip:!wire},()=>{
 const {deadline,admitsSmall,newAttempt,applyAck}=require('./companion-ack-policy.cjs');
 const d=JSON.parse(fs.readFileSync(wire,'utf8')).ackPolicy;
 a.ok(d&&d.schema==='faceclaw-ack-policy/1','fresh Kotlin ACK evidence required');
 a.deepEqual(d.deadlines.map(v=>v.slice(0,3)),[[1000,1000,0],[1000,1000,2500],[1000,6200,2500],[1000,1000,900]]);
 for(const [sent,write,ack,expected] of d.deadlines)a.equal(deadline(sent,write,ack),expected);
 a.deepEqual(d.admission.map(v=>v.slice(0,4)),[[3,false,240,512],[7,false,240,512],[8,false,240,512],[3,false,240,513],[3,true,240,512],[3,false,1,1]]);
 for(const [count,stock,sid,size,expected] of d.admission){
  const inFlight=Array.from({length:count},(_,i)=>({sid:stock&&i===0?1:240,size:1}));
  a.equal(admitsSmall(inFlight,{sid,size}),expected);
 }
 a.equal(d.attempts.length,2);a.deepEqual(d.attempts.map(x=>x.required),[3,2]);
 for(const v of d.attempts){
  a.equal(v.stream,71);a.equal(v.size,1);a.equal(v.checksum,require('./protocol.cjs').crc(Uint8Array.of(28)));
  let state=newAttempt(v.required,v.stream,v.size,v.checksum);
  a.equal(v.steps.length,v.required===3?9:1);
  const fields=v.steps.map(x=>x.slice(0,6));
  const normal=[71,0,2,1,v.checksum,false];
  if(v.required===3)a.deepEqual(fields,[[70,0,1,1,v.checksum,false],[71,1,1,1,v.checksum,false],[71,0,1,2,v.checksum,false],[71,0,1,1,0,false],normal,normal,[71,0,1,1,v.checksum,false],[71,0,1,0,0,true],normal]);
  else a.deepEqual(fields,[normal]);
  for(const [stream,message,lens,size,checksum,nack,accepted,mask,retry,complete] of v.steps){
   const r=applyAck(state,{stream,message,lens,size,checksum,nack});state=r.state;
   a.deepEqual([r.accepted,state.mask,state.retry,r.complete],[accepted,mask,retry,complete]);
  }
 }
});

test('fresh Kotlin ordered completion and whole-window replay matches reference',{skip:!wire},()=>{
 const {windowOutcome}=require('./companion-ack-policy.cjs');
 const d=JSON.parse(fs.readFileSync(wire,'utf8')).orderedPolicy;
 a.ok(d&&d.schema==='faceclaw-ordered-policy/1');
 a.deepEqual(d.cases.map(c=>c.id),['before-deadline','expired-head','complete-head','tail-nack','head-nack','stock-only']);
 const expectedStates=[
 [[0,1,3,0,false,1],[1,240,3,0,false,100],[2,240,2,2,false,100]],
 [[0,1,3,0,false,1],[1,240,3,0,false,100],[2,240,2,2,false,100]],
 [[0,1,3,0,false,1],[1,240,3,3,false,100],[2,240,2,2,false,100]],
 [[0,1,3,0,false,1],[1,240,3,3,false,100],[2,240,2,2,true,100]],
 [[0,1,3,0,false,1],[1,240,3,3,true,100],[2,240,2,2,true,100]],
 [[0,1,3,0,false,1]]
 ];
 a.deepEqual(d.cases.map(c=>c.now),[99,100,100,100,100,100]);
 for(const [i,v] of d.cases.entries()){
  a.deepEqual(v.messages,expectedStates[i],v.id);
  const m=v.messages.map(([id,sid,required,mask,retry,deadline])=>({id,sid,required,mask,retry,deadline}));
  a.deepEqual(windowOutcome(m,v.now),{head:v.head,replay:v.replay},v.id);
 }
});
