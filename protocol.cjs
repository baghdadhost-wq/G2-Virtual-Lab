// Independently implemented limited Faceclaw wire model. No physical BLE access.
'use strict';
const bytes=x=>{if(!(x instanceof Uint8Array))throw Error('expected bytes');return x};
const fail=m=>{throw Error(m)};
function crc(data){let c=65535;for(const v of bytes(data)){c^=v<<8;for(let i=0;i<8;i++)c=((c<<1)^((c&32768)?4129:0))&65535}return c}
const u16=(b,p)=>b[p]+256*b[p+1];
const put=(b,p,v)=>{b[p]=v&255;b[p+1]=v>>>8};
function encode(body,mask=3,stream=0,mtu=247){
 bytes(body);if(body.length>65535||![1,2,3].includes(mask)||!Number.isInteger(stream)||stream<0||stream>255||!Number.isInteger(mtu)||mtu<23||mtu>517)fail('invalid transport parameters');
 return frameRecord(body,mask|8,crc(body),stream,mtu);
}
function frameRecord(wire,flags,checksum,stream=0,mtu=247){
 bytes(wire);const mask=flags&3;if(!mask||flags&240||wire.length>65535||!Number.isInteger(checksum)||checksum<0||checksum>65535||!Number.isInteger(stream)||stream<0||stream>255||!Number.isInteger(mtu)||mtu<23||mtu>517)fail('invalid record parameters');
 const record=new Uint8Array(wire.length+5);record[0]=flags;put(record,1,wire.length);put(record,3,checksum);record.set(wire,5);
 const out=[],capacity=Math.min(252,mtu-14);
 for(let i=0;i<record.length;i+=capacity){const fragment=record.subarray(i,i+capacity),p=new Uint8Array(fragment.length+11);p.set([170,33,(stream+out.length)&255,fragment.length+3,1,1,240,0,mask|(i===0?128:0)|(i+fragment.length===record.length?64:0)]);p.set(fragment,9);put(p,p.length-2,crc(p.subarray(8,-2)));out.push(p)}
 return out;
}
class Receiver{
 constructor({raw=false}={}){this.raw=raw;this.reset()}
 reset(){this.parts=null;this.total=0;this.next=0;this.mask=0}
 ingest(packet){
  try{
   const p=bytes(packet),n=p.length;
   if(n<12||n>263||p[0]!==170||p[1]!==33||p[3]!==n-8||p[4]!==1||p[5]!==1||p[6]!==240||p[7]!==0||crc(p.subarray(8,-2))!==u16(p,n-2))fail('bad packet');
   const flags=p[8],mask=flags&3,start=!!(flags&128),end=!!(flags&64);
   if(!mask||(flags&60))fail('bad packet flags');
   if(start){this.reset();this.parts=[];this.mask=mask;this.next=p[2]}
   if(!this.parts||this.mask!==mask||this.next!==p[2])fail('unexpected fragment');
   this.next=(p[2]+1)&255;const f=p.slice(9,-2);this.total+=f.length;if(this.total>65540)fail('record too large');this.parts.push(f);
   if(!end)return null;
   const b=new Uint8Array(this.total);let offset=0;for(const part of this.parts){b.set(part,offset);offset+=part.length}this.reset();
   if(b.length<5||(b[0]&3)!==mask||(b[0]&240)||u16(b,1)!==b.length-5)fail('bad record');
   if(this.raw)return {mask,flags:b[0],checksum:u16(b,3),wire:b.slice(5)};
   if(b[0]&4)fail('persistent compression unsupported');
   const body=b.slice(5);if(crc(body)!==u16(b,3))fail('bad body checksum');
   return {mask,body};
  }catch(e){this.reset();throw e}
 }
}
function parseAcks(p){
 bytes(p);const n=p.length;
 if(n<19||n>40||(n-19)%7||p[0]!==170||p[1]!==18||p[3]!==n-8||p[4]!==1||p[5]!==1||p[6]!==240||p[7]!==0||![1,3].includes(p[8])||![1,2].includes(p[12])||(p[8]===3&&n!==19)||crc(p.subarray(8,-2))!==u16(p,n-2))fail('bad ACK');
 const out=[{nack:p[8]===3,stream:p[9],message:u16(p,10),lens:p[12],size:u16(p,13),checksum:u16(p,15)}];
 for(let i=17;i<n-2;i+=7)out.push({nack:false,stream:p[i],message:u16(p,i+1),lens:p[12],size:u16(p,i+3),checksum:u16(p,i+5)});
 return out;
}
function makeAck({stream=0,message=0,lens=1,size=0,checksum=0,nack=false}){
 if(![1,2].includes(lens))fail('invalid lens');for(const [v,max] of [[stream,255],[message,65535],[size,65535],[checksum,65535]])if(!Number.isInteger(v)||v<0||v>max)fail('invalid ACK field');
 const p=new Uint8Array(19);p.set([170,18,0,11,1,1,240,0,nack?3:1,stream]);put(p,10,message);p[12]=lens;put(p,13,size);put(p,15,checksum);put(p,17,crc(p.subarray(8,17)));return p;
}
// Deliberately narrow: screen-only clear and RLE bounding box, no root lists or resource cache.
class Screen{
 constructor(w=640,h=480){if(!Number.isInteger(w)||!Number.isInteger(h)||w<1||h<1||w>640||h>480)fail('invalid dimensions');this.w=w;this.h=h;this.staged=new Uint8Array(w*h);this.displayed=this.staged.slice()}
 apply(b){
  bytes(b);if(!b.length)fail('empty command');
  if(b[0]===28){if(b.length!==1)fail('unsupported present variant');this.displayed=this.staged.slice();return}
  if(b[0]===27){if(b.length!==3||u16(b,1)!==65535)fail('root lists unsupported');return}
  if(b[0]!==26||b.length<3)fail('unsupported command');
  const count=u16(b,1);if(count>4096)fail('too many calls');let pos=3;const staged=this.staged.slice();
  for(let k=0;k<count;k++){
   if(pos+2>b.length)fail('truncated call length');const len=u16(b,pos);pos+=2;if(len<2||pos+len>b.length)fail('bad call length');const c=b.subarray(pos,pos+len);pos+=len;
   if(c[1]!==0)fail('call flags unsupported');
   if(c[0]===9){if(len!==3||c[2]>15)fail('invalid clear');staged.fill(c[2]);continue}
   if(c[0]!==1||len<7||c[2]>1)fail('unsupported draw call');
   const wide=c[2]===1;let x,y,w,h,p;if(wide){if(len<11)fail('truncated box');x=u16(c,3);y=u16(c,5);w=u16(c,7);h=u16(c,9);p=11}else{x=c[3]*4;y=c[4]*2;w=c[5]*4;h=c[6]*2;p=7}
   if(!w||!h||x+w>this.w||y+h>this.h)fail('box outside screen');let i=0;
   while(p<len){const v=c[p++];let run=v>>>4;if(!run){if(p>=len)fail('truncated RLE');run=c[p++];if(!run){if(p+2>len)fail('truncated long RLE');run=u16(c,p);p+=2}}if(!run||i+run>w*h)fail('invalid RLE length');for(let j=0;j<run;j++,i++)staged[(y+Math.floor(i/w))*this.w+x+i%w]=v&15}
   if(i!==w*h)fail('incomplete RLE');
  }
  if(pos!==b.length)fail('trailing draw bytes');this.staged=staged;
 }
}
class Pair{
 constructor(w=640,h=480){this.screens={1:new Screen(w,h),2:new Screen(w,h)};this.online={1:true,2:true};this.drop={1:false,2:false};this.lostAck={1:false,2:false};this.clock=0;this.delay={1:0,2:0};this.message=0;this.log=[]}
 deliver(packets){
  const rx=new Receiver();let msg=null;for(const p of packets){if(msg)fail('multiple records');msg=rx.ingest(p)}if(!msg)fail('incomplete record');
  const id=(++this.message)&65535,stream=packets[0][2],results={},acks=[];
  for(const side of [1,2])if(msg.mask&side){this.clock+=this.delay[side];let result;
   if(!this.online[side])result='offline';else if(this.drop[side]){this.drop[side]=false;result='timeout'}else{
    let rejected=false;try{this.screens[side].apply(msg.body)}catch(e){rejected=true}
    if(this.lostAck[side]){this.lostAck[side]=false;result='unknown'}else{result=rejected?'nack':'ack';acks.push(makeAck({stream,message:id,lens:side,size:msg.body.length,checksum:crc(msg.body),nack:rejected}))}
   }results[side]=result;this.log.push({time:this.clock,id,side,result});if(this.log.length>1000)this.log.shift()
  }return {id,results,acks,ok:Object.values(results).every(v=>v==='ack')};
 }
}
module.exports={crc,encode,frameRecord,Receiver,parseAcks,makeAck,Screen,Pair};
