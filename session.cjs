'use strict';
// Deterministic, conservative session test double. Not physical GATT or upstream retry policy.
const {encode,Receiver,crc,makeAck,parseAcks}=require('./protocol.cjs');
const {SceneScreen}=require('./scene.cjs');
const BACKOFF=[2000,6000,10000],SIDES=[1,2];
const need=(ok,m)=>{if(!ok)throw Error(m)};
const ms=n=>{need(Number.isSafeInteger(n)&&n>=0&&n<=3600000,'invalid delay');return n};
class Session{
 constructor({width=640,height=480,timeout=3500,mtu=247}={}){
  this.width=width;this.height=height;this.timeout=ms(timeout);need(timeout>0,'zero timeout');encode(new Uint8Array(),3,0,mtu);this.mtu=mtu;
  this.now=0;this.events=[];this.order=0;this.serial=0;this.active=null;this.last=null;this.log=[];this.lenses={};
  for(const side of SIDES)this.lenses[side]={online:true,available:true,ready:true,epoch:1,reconnectToken:0,screen:this.newScreen(side),fault:{}};
 }
 newScreen(side){return new SceneScreen(this.width,this.height,undefined,side===2)}
 lens(side){need(SIDES.includes(side),'invalid lens');return this.lenses[side]}
 record(type,info={}){this.log.push({at:this.now,type,...info});if(this.log.length>1000)this.log.shift()}
 schedule(delay,fn){this.events.push({at:this.now+ms(delay),order:this.order++,fn})}
 advance(delta=0){const end=this.now+ms(delta);let count=0;for(;;){this.events.sort((a,b)=>a.at-b.at||a.order-b.order);const e=this.events[0];if(!e||e.at>end)break;need(++count<=100000,'event limit');this.events.shift();this.now=e.at;e.fn()}this.now=end;return this.status()}
 status(){const p=this.active||this.last;return {time:this.now,pending:!!this.active,transaction:p?{id:p.id,result:{...p.result}}:null,lenses:Object.fromEntries(SIDES.map(s=>{const l=this.lens(s);return [s,{online:l.online,ready:l.ready,available:l.available,epoch:l.epoch}]}))}}
 configure(side,fault={}){const l=this.lens(side);for(const k of Object.keys(fault))need(['delivery','ack','drop','dropAck','duplicate','corruptAck','reverseFragments','dropFragment','corruptFragment'].includes(k),'unknown fault');
  for(const k of ['delivery','ack'])if(fault[k]!==undefined)ms(fault[k]);
  for(const k of ['drop','dropAck','duplicate','corruptAck','reverseFragments','dropFragment','corruptFragment'])if(fault[k]!==undefined)need(typeof fault[k]==='boolean','invalid fault flag');
  l.fault={...fault};
 }
 validateSend(body,mask){
  need(!this.active,'transaction in flight');need(body instanceof Uint8Array&&body.length>0&&body.length<=65535,'invalid command length');need([1,2,3].includes(mask),'invalid lens mask');
  const selected=SIDES.filter(s=>mask&s);for(const side of selected){const l=this.lens(side);need(l.online&&l.ready,'lens offline or resync required: '+side)}return selected;
 }
 send(body,mask=3){this.validateSend(body,mask);return this.submit(body,mask,encode(body,mask,(this.serial+1)&255,this.mtu))}
 submit(body,mask,packets){
  const selected=this.validateSend(body,mask);
  const id=++this.serial,stream=id&255,message=id&65535,checksum=crc(body);
  const tx={id,stream,message,mask,size:body.length,checksum,epochs:{},result:{},executed:{},packets};
  this.active=tx;this.record('send',{id,mask,packets:packets.length,bytes:body.length,wireBytes:packets.reduce((n,p)=>n+p.length,0)});
  for(const side of selected){const l=this.lens(side);tx.epochs[side]=l.epoch;tx.result[side]='pending';const f={...l.fault};l.fault={};const delay=f.delivery??10;
   this.schedule(delay,()=>this.deliver(tx,side,f));
   if(f.duplicate)this.schedule(delay+1,()=>this.deliver(tx,side,f));
  }
  this.schedule(this.timeout,()=>{if(this.active!==tx)return;for(const side of selected)if(tx.result[side]==='pending'){tx.result[side]='unknown';const l=this.lens(side);if(l.epoch===tx.epochs[side])l.ready=false;this.record('timeout',{id,side})}this.finish(tx)});
  return id;
 }
 deliver(tx,side,f){
  const l=this.lens(side);if(!l.online||l.epoch!==tx.epochs[side]){this.record('stale-delivery',{id:tx.id,side});return}
  if(f.drop){this.record('dropped',{id:tx.id,side});return}
  if(!(side in tx.executed)){
   let nack=false;
   try{const decoded=this.decodeDelivery(tx,side,f);need(decoded&&decoded.mask===tx.mask&&decoded.body.length===tx.size&&crc(decoded.body)===tx.checksum,'incomplete or mismatched record');l.screen.apply(decoded.body)}
   catch(e){nack=true;this.record('execution-error',{id:tx.id,side,error:e.message})}
   tx.executed[side]=nack;this.record('executed',{id:tx.id,side,nack})
  }else this.record('duplicate-delivery',{id:tx.id,side});
  if(f.dropAck){this.record('ack-dropped',{id:tx.id,side});return}
  const ack=makeAck({stream:tx.stream,message:tx.message,lens:side,size:tx.size,checksum:tx.checksum,nack:tx.executed[side]});
  if(f.corruptAck)ack[10]^=1;
  this.schedule(f.ack??20,()=>this.receiveAck(ack,tx.epochs[side],tx.id));
 }
 receiverFor(side){return new Receiver()}
 decodeDelivery(tx,side,f){
  const rx=this.receiverFor(side);let decoded=null;let packets=f.reverseFragments?[...tx.packets].reverse():[...tx.packets];
  if(f.dropFragment)packets.splice(Math.floor(packets.length/2),1);
  if(f.corruptFragment&&packets.length){const i=Math.floor(packets.length/2);packets[i]=packets[i].slice();packets[i][9]^=1}
  try{for(const p of packets){if(decoded)throw Error('extra record');decoded=rx.ingest(p)}need(decoded,'incomplete record');return decoded}catch(e){rx.reset();throw e}
 }
 receiveAck(packet,epoch,transactionId){
  let parsed;try{parsed=parseAcks(packet)}catch(e){this.record('invalid-ack');return false}
  const tx=this.active;if(!tx||tx.id!==transactionId){this.record('stale-ack',{id:transactionId});return false}
  let accepted=false;
  for(const a of parsed){
   const l=this.lens(a.lens);
   if(!(tx.mask&a.lens)||!l.online||l.epoch!==epoch||tx.epochs[a.lens]!==epoch||a.stream!==tx.stream||a.message!==tx.message||a.size!==tx.size||a.checksum!==tx.checksum){this.record('mismatched-ack',{id:tx.id,side:a.lens});continue}
   if(tx.result[a.lens]!=='pending'){this.record('duplicate-ack',{id:tx.id,side:a.lens});continue}
   tx.result[a.lens]=a.nack?'nack':'ack';if(a.nack)l.ready=false;
   this.record('ack',{id:tx.id,side:a.lens,nack:a.nack});accepted=true;
  }
  this.finish(tx);return accepted;
 }
 finish(tx){if(this.active===tx&&!Object.values(tx.result).includes('pending')){this.active=null;this.last=tx;this.record('complete',{id:tx.id,ok:Object.values(tx.result).every(v=>v==='ack')})}}
 disconnect(side,{auto=true}={}){
  const l=this.lens(side);l.online=false;l.ready=false;l.epoch++;const token=++l.reconnectToken;this.record('disconnect',{side});
  const tx=this.active;if(tx&&tx.result[side]==='pending'){tx.result[side]='unknown';this.finish(tx)}
  if(auto)this.tryReconnect(side,token,0);
 }
 setAvailable(side,value){need(typeof value==='boolean','availability flag');const l=this.lens(side);l.available=value;if(!value&&l.online)this.disconnect(side)}
 tryReconnect(side,token,attempt){
  if(attempt>=BACKOFF.length){this.record('reconnect-exhausted',{side});return}
  this.schedule(BACKOFF[attempt],()=>{const l=this.lens(side);if(l.reconnectToken!==token||l.online)return;this.record('reconnect-attempt',{side,attempt:attempt+1});if(l.available)this.connect(side);else this.tryReconnect(side,token,attempt+1)})
 }
 connect(side){const l=this.lens(side);if(!l.available)return false;if(l.online)return true;l.reconnectToken++;l.online=true;l.ready=false;l.epoch++;this.record('connected-resync-required',{side});return true}
 resync(side){
  const l=this.lens(side);need(l.online&&!this.active,'resync requires connected idle session');
  // Explicit lab-only reset: physical firmware would require a verified complete state rebuild.
  l.epoch++;l.screen=this.newScreen(side);l.ready=true;this.record('virtual-reset',{side});
 }
}
module.exports={Session,BACKOFF};
