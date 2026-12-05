'use strict';
const {Screen}=require('./protocol.cjs');
const u16=(b,i)=>b[i]+256*b[i+1],u32=(b,i)=>u16(b,i)+65536*u16(b,i+2);
const need=(c,m)=>{if(!c)throw Error(m)};
const MAX_CACHE=320*1024; // laboratory budget; not a measured firmware allocator
function image(data){
 need(data.length>=3&&!(data[0]&~12),'unsupported image flags');
 const large=!!(data[0]&4),rle=!!(data[0]&8),header=large?5:3;
 need(data.length>=header,'truncated image header');
 const w=large?u16(data,1):data[1],h=large?u16(data,3):data[2];
 need(w>=1&&w<=640&&h>=1&&h<=480,'image dimensions');
 const pixels=new Uint8Array(w*h);
 if(rle){let p=header,i=0;while(i<pixels.length){need(p<data.length,'truncated RLE');const v=data[p++];let n=v>>4;if(!n){need(p<data.length,'truncated run');n=data[p++];if(!n){need(p+2<=data.length,'truncated long run');n=u16(data,p);p+=2}}need(n>0&&i+n<=pixels.length,'RLE overflow');pixels.fill(v&15,i,i+n);i+=n}need(p===data.length,'trailing RLE')}
 else{const stride=Math.ceil(w/2);need(data.length===header+stride*h,'raw image size');for(let y=0;y<h;y++)for(let x=0;x<w;x++){const b=data[header+y*stride+(x>>1)];pixels[y*w+x]=x&1?b&15:b>>4}}
 return {w,h,pixels};
}
function literal(b,pos){need(pos<b.length,'coordinate missing');const f=b[pos++];let size=f<128?1:f<192?2:f<224?3:f<240?4:f===240?5:0;need(size&&pos+size-1<=b.length,'unsupported coordinate');let value=size===5?0:f&((1<<(8-size))-1);for(let i=1;i<size;i++)value=(value<<8)|b[pos++];const bits=[0,7,14,21,28,32][size];return {value:bits===32?value:(value<<(32-bits))>>(32-bits),pos}}
class ResourceScreen extends Screen{
 constructor(w=640,h=480,budget=MAX_CACHE){super(w,h);need(Number.isInteger(budget)&&budget>0&&budget<=8*1024*1024,'cache budget');this.budget=budget;this.resources=new Map()}
 used(map=this.resources){let n=0;for(const r of map.values())n+=r.data.length;return n}
 apply(b){
  need(b instanceof Uint8Array&&b.length>0,'invalid command');
  if(b[0]===21||b[0]===22){this.resourceCommand(b);return}
  if(b[0]!==26){super.apply(b);return}
  need(b.length>=3,'truncated draw');const count=u16(b,1);need(count<=4096,'too many calls');
  const previous=this.staged;this.staged=previous.slice();let p=3;
  try{for(let i=0;i<count;i++){
   need(p+2<=b.length,'truncated call length');const len=u16(b,p);p+=2;need(len>=2&&p+len<=b.length,'invalid call');const c=b.subarray(p,p+len);p+=len;
   if(c[0]!==4){const one=new Uint8Array(len+5);one.set([26,1,0,len&255,len>>8]);one.set(c,5);super.apply(one);continue}
   need(c[1]===0&&len>=7,'unsupported image call flags');
   const resource=this.resources.get(u16(c,2));need(resource&&resource.next===resource.data.length,'image missing or incomplete');
   const img=image(resource.data);let x=literal(c,4),y=literal(c,x.pos);need(y.pos+1===c.length,'image call length');
   const options=c[y.pos];need(!(options&~63),'image options unsupported');
   for(let yy=0;yy<img.h;yy++)for(let xx=0;xx<img.w;xx++){
    const dx=x.value+xx,dy=y.value+yy;if(dx<0||dy<0||dx>=this.w||dy>=this.h)continue;
    let v=img.pixels[yy*img.w+xx];if(v===0&&(options&16))continue;if(options&32)v=15-v;this.staged[dy*this.w+dx]=Math.floor(v*(options&15)/15)
   }
  }need(p===b.length,'trailing draw bytes')}catch(e){this.staged=previous;throw e}
 }
 validateResource(data){image(data)}
 resourceCommand(b){
  need(b.length>=3,'truncated resource command');const count=u16(b,1);need(count<=4096,'resource count');const next=new Map(this.resources);let p=3;
  for(let i=0;i<count;i++){
   if(b[0]===22){need(p+2<=b.length,'truncated eviction');next.delete(u16(b,p));p+=2;continue}
   need(p+10<=b.length,'truncated upload');const id=u16(b,p),total=u32(b,p+2),off=u16(b,p+6),len=u16(b,p+8);p+=10;
   need(id<65534&&total>=3&&total<=65536&&len>0&&off+len<=total&&p+len<=b.length,'invalid upload chunk');
   const existing=next.get(id);let data;
   if(off===0){need(this.used(next)-(existing?.data.length||0)+total<=this.budget,'cache budget exceeded');data=new Uint8Array(total)}
   else{need(existing&&existing.data.length===total&&existing.next===off,'missing or out-of-order chunk');data=existing.data.slice()}
   data.set(b.subarray(p,p+len),off);p+=len;
   if(off+len===total)this.validateResource(data);
   next.set(id,{data,next:off+len});
  }
  need(p===b.length,'trailing resource bytes');this.resources=next;
 }
}
module.exports={ResourceScreen,image,literal,MAX_CACHE};
