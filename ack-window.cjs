'use strict';
// Independent virtual ACK ledger, not a BLE implementation or a verified firmware window size.
const {crc,parseAcks}=require('./protocol.cjs');
const sides=[1,2],need=(v,m)=>{if(!v)throw Error(m)};
class AckWindow {
 constructor({limit=4,timeout=3500}={}){
  need(Number.isInteger(limit)&&limit>=1&&limit<=4,'invalid virtual window');
  need(Number.isSafeInteger(timeout)&&timeout>0&&timeout<=3600000,'invalid timeout');
  this.limit=limit;this.timeout=timeout;this.now=0;this.serial=0;this.active=new Map();this.history=[];
  this.lanes=Object.fromEntries(sides.map(s=>[s,{epoch:1,online:true,ready:true,seen:new Set()}]));
 }
 lane(side){need(sides.includes(side),'invalid lens');return this.lanes[side]}
 pending(side){return [...this.active.values()].filter(t=>t.result[side]==='pending')}
 snapshot(t){return {id:t.id,stream:t.stream,message:t.message,size:t.size,checksum:t.checksum,mask:t.mask,deadline:t.deadline,result:{...t.result},epochs:{...t.epochs}}}
 finish(){for(const [id,t] of this.active)if(!Object.values(t.result).includes('pending')){this.active.delete(id);this.history.push(this.snapshot(t));if(this.history.length>64)this.history.shift()}}
 invalidate(side){const l=this.lane(side);l.ready=false;for(const t of this.pending(side))t.result[side]='unknown';this.finish()}
 advance(now){need(Number.isSafeInteger(now)&&now>=this.now,'invalid virtual time');this.now=now;
  for(const side of sides)if(this.pending(side).some(t=>t.deadline<=now))this.invalidate(side);
 }
 submit(body,mask=3,now=this.now){
  need(body instanceof Uint8Array&&body.length>0&&body.length<=65535,'invalid command');
  need([1,2,3].includes(mask),'invalid mask');this.advance(now);
  need(this.serial<Number.MAX_SAFE_INTEGER&&now<=Number.MAX_SAFE_INTEGER-this.timeout,'virtual counter exhausted');
  const targets=sides.filter(s=>mask&s),id=this.serial+1,message=id&65535;
  for(const s of targets){const l=this.lane(s);need(l.online&&l.ready,'lens requires rebuild');need(this.pending(s).length<this.limit,'window full');need(!l.seen.has(message),'wire identity reuse requires rebuild')}
  const t={id,stream:id&255,message,size:body.length,checksum:crc(body),mask,deadline:now+this.timeout,epochs:{},result:{}};
  for(const s of targets){const l=this.lane(s);l.seen.add(message);t.epochs[s]=l.epoch;t.result[s]='pending'}
  this.serial=id;this.active.set(id,t);return this.snapshot(t);
 }
 receive(packet,{side,epoch,now=this.now}){
  const l=this.lane(side);this.advance(now);
  if(!l.online||!l.ready||epoch!==l.epoch)return 0;
  let acks;try{acks=parseAcks(packet)}catch{return 0}
  if(acks.some(a=>a.lens!==side))return 0;
  let accepted=0;
  for(const a of acks){
   const t=this.pending(side).find(t=>t.epochs[side]===epoch&&t.stream===a.stream&&t.message===a.message&&t.size===a.size&&t.checksum===a.checksum);
   if(!t)continue;t.result[side]=a.nack?'nack':'ack';accepted++;
   if(a.nack){this.invalidate(side);break}
  }
  this.finish();return accepted;
 }
 disconnect(side,now=this.now){const l=this.lane(side);this.advance(now);l.online=false;l.epoch++;this.invalidate(side)}
 rebuild(side,now=this.now){const l=this.lane(side);this.advance(now);need(this.pending(side).length===0,'lens has pending commands');l.epoch++;l.online=true;l.ready=true;l.seen.clear()}
 status(){return {scope:'virtual ACK ledger only',time:this.now,active:[...this.active.values()].map(t=>this.snapshot(t)),history:this.history.map(t=>({...t,result:{...t.result},epochs:{...t.epochs}})),lenses:Object.fromEntries(sides.map(s=>{const l=this.lane(s);return [s,{online:l.online,ready:l.ready,epoch:l.epoch,pending:this.pending(s).length}]}))}}
}
module.exports={AckWindow};
