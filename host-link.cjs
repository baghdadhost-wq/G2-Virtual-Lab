'use strict';
// Host test-only wire endpoint. Reuses the lab codec, persistent receiver and scene
// renderer. No socket, device identity, BLE advertising or production auth bypass.
const {Session}=require('./session.cjs');
const {CompressedReceiver}=require('./compression.cjs');
const {crc,makeAck}=require('./protocol.cjs');
const DISPLAY=new Set([21,22,26,27,28,29]);
const FIXTURE=new Set([5,7,10,11,16,17,30,31,34]);
const need=(ok,m)=>{if(!ok)throw Error(m)};
const hex=b=>Buffer.from(b).toString('hex');
function unhex(s){need(typeof s==='string'&&s.length>=24&&s.length<=526&&s.length%2===0&&/^[0-9a-f]+$/.test(s),'invalid packet hex');return Uint8Array.from(Buffer.from(s,'hex'))}
class HostLink{
 constructor(width=64,height=32){
  this.session=new Session({width,height});this.links={};
  for(const side of [1,2]){this.session.disconnect(side,{auto:false});this.links[side]={phase:'offline',rx:new CompressedReceiver()}}
  this.stats={writes:0,display:0,presents:0,fixture:0,nacks:0};
 }
 arm(side){need(side===1||side===2,'invalid ingress');return this.links[side]}
 connect(side){const a=this.arm(side);need(a.phase==='offline','already connected');need(this.session.connect(side),'connect refused');this.session.resync(side);a.rx.reset();a.phase='connected'}
 discover(side){const a=this.arm(side);need(a.phase==='connected','discovery out of order');a.phase='discovered'}
 subscribe(side){const a=this.arm(side);need(a.phase==='discovered','subscribe out of order');a.phase='ready'}
 disconnect(side){const a=this.arm(side);if(a.phase==='offline')return;this.session.disconnect(side,{auto:false});a.rx.reset();a.phase='offline'}
 write(side,packets){
  const a=this.arm(side);need(a.phase==='ready','notification subscription required');
  need(Array.isArray(packets)&&packets.length>0&&packets.length<=5100,'packet count');
  const stream=packets[0][2];let decoded=null;
  try{
   need((packets[0][8]&128)!==0,'missing start');
   for(let i=0;i<packets.length;i++){need(!decoded,'multiple records');need(i===0||!(packets[i][8]&128),'nested record');decoded=a.rx.ingest(packets[i])}
   need(decoded&&decoded.body.length,'incomplete or empty record');
  }catch(e){a.rx.reset();throw e}
  this.stats.writes++;
  const {body,mask}=decoded,targets=[1,2].filter(s=>mask&s);
  need(targets.every(s=>this.arm(s).phase==='ready'),'target not ready');
  // Existing Session allocates synthetic message IDs on send(); externally
  // supplied wire must retain the original stream ID and message ID zero.
  // Use its per-lens SceneScreen directly rather than re-encoding the input.
  if(FIXTURE.has(body[0])){this.stats.fixture++;return {fixture:hex(body)}}
  const acks=[];
  for(const lens of targets){
   let nack=false;
   try{need(DISPLAY.has(body[0]),'unsupported opcode');this.session.lens(lens).screen.apply(body)}
   catch(e){nack=true;this.stats.nacks++}
   acks.push(makeAck({stream,message:0,lens,size:body.length,checksum:crc(body),nack}));
  }
  this.stats.display++;
  if(body[0]===28&&!acks.some(p=>p[8]===3))this.stats.presents++;
  return {acks};
 }
 command(line){
  need(typeof line==='string'&&line.length<=200000,'request limit');
  const [op,s,...rest]=line.split(' '),side=Number(s);
  if(op==='STATS'){need(s===undefined,'unexpected argument');return 'OK '+JSON.stringify(this.stats)}
  if(op==='WRITE'){need(rest.length===1,'write format');const r=this.write(side,rest[0].split(',').map(unhex));return r.fixture!==undefined?'FIXTURE '+r.fixture:'ACK '+r.acks.map(hex).join(',')}
  need(!rest.length,'unexpected argument');
  if(op==='SNAP'){this.arm(side);need(this.arm(side).phase==='ready','snapshot not ready');return 'PIXELS '+hex(this.session.lens(side).screen.displayed)}
  const fn={CONNECT:'connect',DISCOVER:'discover',SUBSCRIBE:'subscribe',DISCONNECT:'disconnect'}[op];need(fn&&Object.hasOwn({CONNECT:1,DISCOVER:1,SUBSCRIBE:1,DISCONNECT:1},op),'unsupported operation');this[fn](side);return 'OK';
 }
}
module.exports={HostLink};
if(require.main===module){
 const readline=require('node:readline');
 const link=new HostLink();
 const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity,terminal:false});
 rl.on('line',line=>{try{process.stdout.write(link.command(line)+'\n')}catch(e){process.stdout.write('ERR '+String(e.message).replace(/[\r\n]/g,' ').slice(0,120)+'\n')}});
}
