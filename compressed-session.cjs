'use strict';
// Node-only persistent compression integrated with the same virtual clock and scene engine.
const {Session}=require('./session.cjs');
const {Encoder,CompressedReceiver}=require('./compression.cjs');
const {Receiver,encode}=require('./protocol.cjs');
class CompressedSession extends Session{
 constructor(options={}){super(options);this.encoder=new Encoder();this.receivers={1:new CompressedReceiver(),2:new CompressedReceiver()};this.encoding=false;this.closed=false;this.metrics={commands:0,logicalBytes:0,wireBytes:0,uncompressedWireBytes:0,recordsWithReset:0,compressedRecords:0}}
 receiverFor(side){return this.receivers[side]}
 async send(body,mask=3){
  if(this.closed||this.encoding)throw Error('compression session closed or encoding');
  const selected=this.validateSend(body,mask),payload=body.slice(),epochs=selected.map(s=>this.lens(s).epoch),serial=this.serial;
  this.encoding=true;
  try{
   const packets=await this.encoder.encode(payload,mask,(serial+1)&255,this.mtu);
   this.validateSend(payload,mask);
   if(serial!==this.serial||selected.some((s,i)=>this.lens(s).epoch!==epochs[i]))throw Error('connection changed during compression');
   const rx=new Receiver({raw:true});let rec;for(const p of packets)rec=rx.ingest(p);
   if(!rec)throw Error('encoder produced incomplete record');
   const id=this.submit(payload,mask,packets),wire=packets.reduce((n,p)=>n+p.length,0);
   this.metrics.commands++;this.metrics.logicalBytes+=payload.length;this.metrics.wireBytes+=wire;this.metrics.uncompressedWireBytes+=encode(payload,mask,(serial+1)&255,this.mtu).reduce((n,p)=>n+p.length,0);
   if(rec.flags&8)this.metrics.recordsWithReset++;
   if(rec.flags&4)this.metrics.compressedRecords++;
   this.record('compression',{id,flags:rec.flags,wireBytes:wire,bodyBytes:payload.length});
   return id;
  }catch(e){this.encoder.close();throw e}finally{this.encoding=false}
 }
 finish(tx){const was=this.active===tx;super.finish(tx);if(was&&!this.active&&Object.values(tx.result).some(v=>v!=='ack')){
  // An ACK failure leaves execution uncertain. Never reuse the sender history.
  this.encoder.close();this.record('compression-reset-required',{id:tx.id});
 }}
 disconnect(side,options){super.disconnect(side,options);this.receivers[side].reset();if(!this.encoding&&!this.active)this.encoder.close()}
 resync(side){if(this.encoding)throw Error('encoding in progress');super.resync(side);this.receivers[side].reset();this.encoder.close()}
 close(){if(this.encoding||this.active)throw Error('session busy');this.encoder.close();for(const rx of Object.values(this.receivers))rx.reset();this.closed=true}
}
module.exports={CompressedSession};
