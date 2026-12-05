'use strict';
// Persistent zlib SYNC_FLUSH model. Bounded replay of each compression epoch
// avoids native async state in deterministic tests; it is not a speed benchmark.
const z=require('node:zlib');
const {crc,frameRecord,Receiver}=require('./protocol.cjs');
const MAX_HISTORY=4*1024*1024;
const MAX_BODY=65535;
const opts={finishFlush:z.constants.Z_SYNC_FLUSH};
class Decoder{
 constructor(){this.clear()}
 clear(){this.history=Buffer.alloc(0);this.outLength=0;this.mask=0;this.valid=false}
 accept(rec){
  try{
   const {flags,mask,wire,checksum}=rec;
   if(flags&8){this.clear();this.valid=true;this.mask=mask}
   if(!this.valid||mask!==this.mask)throw Error('compression reset required');
   let body;
   if(flags&4){
    if(wire.length<4||!Buffer.from(wire).subarray(-4).equals(Buffer.from([0,0,255,255])))throw Error('missing SYNC_FLUSH boundary');
    const next=Buffer.concat([this.history,wire]);if(next.length>MAX_HISTORY)throw Error('compressed history limit');
    const all=z.inflateSync(next,{...opts,maxOutputLength:Math.min(MAX_HISTORY,this.outLength+MAX_BODY)});
    if(all.length<this.outLength)throw Error('invalid inflation history');
    body=all.subarray(this.outLength);this.history=next;this.outLength=all.length;
   }else{
    body=Buffer.from(wire);
    // A raw fallback does not advance the deflate stream.
   }
   if(body.length>MAX_BODY||crc(body)!==checksum)throw Error('decoded CRC or size mismatch');
   return {mask,body:Uint8Array.from(body)};
  }catch(e){this.clear();throw e}
 }
}
class CompressedReceiver{
 constructor(){this.rx=new Receiver({raw:true});this.decoder=new Decoder()}
 reset(){this.rx.reset();this.decoder.clear()}
 ingest(p){try{const rec=this.rx.ingest(p);return rec?this.decoder.accept(rec):null}catch(e){this.reset();throw e}}
}
// A native zlib stream emits independent record deltas without replaying its input.
// Concurrent sends are rejected so compressor order is unambiguous.
class Encoder{
 constructor(){this.mask=0;this.stream=null;this.busy=false;this.total=0}
 close(){if(this.busy)throw Error('encoder busy');this.dispose()}
 dispose(){if(this.stream)this.stream.destroy();this.stream=null;this.mask=0;this.total=0}
 async encode(body,mask=3,sequence=0,mtu=247){
  if(!(body instanceof Uint8Array)||body.length>MAX_BODY||![1,2,3].includes(mask)||!Number.isInteger(sequence)||sequence<0||sequence>255||!Number.isInteger(mtu)||mtu<23||mtu>517)throw Error('invalid compression parameters');
  if(this.busy)throw Error('encoder busy');this.busy=true;
  try{
   let reset=false;if(!this.stream||this.mask!==mask||this.total+body.length>MAX_HISTORY){this.dispose();this.stream=z.createDeflate();this.mask=mask;reset=true}
   const stream=this.stream,parts=[];
   const compressed=await new Promise((resolve,reject)=>{
    const data=c=>parts.push(c);
    const cleanup=()=>{stream.off('data',data);stream.off('error',error)};
    const error=e=>{cleanup();reject(e)};
    stream.on('data',data);stream.once('error',error);
    stream.write(body,e=>{if(e){error(e);return}stream.flush(z.constants.Z_SYNC_FLUSH,()=>{cleanup();resolve(Buffer.concat(parts))})});
   });
   this.total+=body.length;
   if(compressed.length>MAX_BODY){this.dispose();return frameRecord(body,mask|8,crc(body),sequence,mtu)}
   return frameRecord(compressed,mask|(compressed.length?4:0)|(reset?8:0),crc(body),sequence,mtu);
  }catch(e){this.dispose();throw e}finally{this.busy=false}
 }
}
module.exports={Encoder,Decoder,CompressedReceiver,MAX_HISTORY};
