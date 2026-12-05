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
