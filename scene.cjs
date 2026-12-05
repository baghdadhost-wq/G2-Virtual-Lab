'use strict';
const {Screen}=require('./protocol.cjs');
const {ResourceScreen,image,literal}=require('./resources.cjs');
const {value}=require('./expression.cjs');
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
const word=(b,i)=>{check(i+2<=b.length,'truncated word');return b[i]+256*b[i+1]};
const signed=(b,i)=>{const n=word(b,i);return n>=32768?n-65536:n};
const SCREEN=65535,CURRENT=65534;
function insideRound(x,y,w,h,r){if(x<0||y<0||x>=w||y>=h)return false;r=Math.min(r,Math.floor(w/2),Math.floor(h/2));const dx=Math.max(0,r-(Math.min(x,w-x-1)+.5)),dy=Math.max(0,r-(Math.min(y,h-y-1)+.5));return dx*dx+dy*dy<=r*r}
function plane(w,h,pixels=new Uint8Array(w*h)){return {w,h,pixels}}
function pack(p){const stride=Math.ceil(p.w/2),b=new Uint8Array(5+stride*p.h);b.set([4,p.w&255,p.w>>8,p.h&255,p.h>>8]);for(let y=0;y<p.h;y++)for(let x=0;x<p.w;x++)b[5+y*stride+(x>>1)]|=p.pixels[y*p.w+x]<<(x&1?0:4);return b}
function glyph(data,offset){
 check(offset>=193&&offset+3<=data.length,'glyph missing');
 const d=data.subarray(offset),flags=d[0],large=!!(flags&4),head=large?5:3;
 check(!(flags&~12)&&d.length>=head,'bad glyph header');
 const w=large?word(d,1):d[1],h=large?word(d,3):d[2];check(w>0&&w<=640&&h>0&&h<=480,'glyph size');
 let p=head;
 if(flags&8){let total=0;while(total<w*h){check(p<d.length,'glyph run truncated');let n=d[p++]>>4;if(!n){check(p<d.length,'glyph run truncated');n=d[p++];if(!n){n=word(d,p);p+=2}}check(n>0&&total+n<=w*h,'glyph run overflow');total+=n}}
 else p+=Math.ceil(w/2)*h;
 check(p<=d.length,'truncated glyph');return image(d.subarray(0,p));
}
function sequence(b,start=0){const count=word(b,start);check(count<=4096,'too many calls');let p=start+2;const calls=[];for(let i=0;i<count;i++){const n=word(b,p);p+=2;check(n>=2&&p+n<=b.length,'bad list call');calls.push(b.subarray(p,p+n));p+=n}check(p===b.length,'trailing sequence data');return calls}
class SceneScreen extends ResourceScreen{
 constructor(w=640,h=480,budget,right=false){super(w,h,budget);this.right=right;this.root=SCREEN;this.presented=null;this.builtin=null;this.animationPending=false}
 validateResource(d){if(d[0]===1){check(d.length>=193,'font header');for(let i=0;i<96;i++){const off=word(d,1+2*i);if(off)glyph(d,off)}}
 else if(d[0]===2)sequence(d,1);else image(d)}
 complete(id,map){const r=map.get(id);check(r&&r.next===r.data.length,'resource missing or incomplete: '+id);return r.data}
 surfaceCommand(b){const count=word(b,1);check(count<=4096&&b.length===3+6*count,'surface length');const map=new Map(this.resources);for(let i=0;i<count;i++){let p=3+6*i;const id=word(b,p),w=word(b,p+2),h=word(b,p+4);check(id<CURRENT&&w>=1&&w<=640&&h>=1&&h<=480,'surface dimensions or id');const n=5+Math.ceil(w/2)*h;check(this.used(map)-(map.get(id)?.data.length||0)+n<=this.budget,'cache budget exceeded');const old=map.get(id);if(old&&old.next===n&&old.data.length===n&&old.data[0]===4&&word(old.data,1)===w&&word(old.data,3)===h)continue;const d=pack(plane(w,h));map.set(id,{data:d,next:d.length})}this.resources=map}
 apply(b){
  check(b instanceof Uint8Array&&b.length>0,'invalid command');
  if(b[0]===29){this.surfaceCommand(b);return}
  if(b[0]===27){check(b.length===3,'root length');this.root=word(b,1);return}
  if(b[0]===28){check(b.length===1,'unsupported present variant');const snap={root:this.root,screen:this.staged.slice(),map:new Map(this.resources)};const result=this.compose(snap,0);this.presented=snap;this.displayed=result.pixels;this.animationPending=result.pending;return}
  if(b[0]!==26){super.apply(b);return}
  const staged=plane(this.w,this.h,this.staged.slice()),map=new Map(this.resources),ctx=this.context(staged,map);
  this.run(sequence(b,1),staged,ctx,0,null);this.staged=staged.pixels;this.resources=map;
 }
 compose(snap,elapsedMs){check(Number.isSafeInteger(elapsedMs)&&elapsedMs>=0&&elapsedMs<=3600000,'invalid animation time');if(snap.root===SCREEN)return {pixels:snap.screen.slice(),pending:false};const staged=plane(this.w,this.h,snap.screen.slice()),out=plane(this.w,this.h),ctx=this.context(staged,new Map(snap.map),elapsedMs);this.list(snap.root,out,ctx,0,null);return {pixels:out.pixels,pending:ctx.frame.animationPending}}
 renderAt(elapsedMs){if(!this.presented)return this.displayed.slice();const r=this.compose(this.presented,elapsedMs);this.displayed=r.pixels;this.animationPending=r.pending;return r.pixels}
 context(screen,map,elapsedMs=0){return {screen,map,remaining:4096,stack:[],frame:{elapsedMs,animationPending:false}}}
 list(id,target,ctx,shift,clip){check(ctx.stack.length<8&&!ctx.stack.includes(id),'list cycle or depth');const d=this.complete(id,ctx.map);check(d[0]===2,'not a display list');ctx.stack.push(id);try{this.run(sequence(d,1),target,ctx,shift,clip)}finally{ctx.stack.pop()}}
 run(calls,target,ctx,shift,clip){for(const c of calls){check(ctx.remaining-->0,'draw call budget');this.call(c,target,ctx,shift,clip)}}
 call(c,initial,ctx,shift,clip){
  const op=c[0],flags=c[1];check(!(flags&~15)&&!((flags&4)&&(flags&8)),'invalid clip flags');
  let p=2,target=initial,targetId=null;
  if(flags&1){targetId=word(c,p);p+=2;const d=this.complete(targetId,ctx.map);check(!(d[0]&~4),'target is not raw image');const im=image(d);target=plane(im.w,im.h,im.pixels);clip=null}
  if(flags&2){check(p<c.length,'depth missing');const raw=c[p++],depth=raw>=128?raw-256:raw;shift+=this.right?-Math.floor((depth+1)/2):Math.floor(depth/2)}
  const coord=()=>{const v=value(c,p,ctx.frame);p=v.pos;return v.value};
  if(flags&12){let x,y,w,h;if(flags&8){try{x=coord();y=coord();w=coord();h=coord()}catch(e){throw Error('animated clip: '+e.message)}if(x< -32768||x>32767||y< -32768||y>32767||w<0||w>65535||h<0||h>65535)x=y=w=h=0}else{x=signed(c,p);y=signed(c,p+2);w=word(c,p+4);h=word(c,p+6);p+=8}
   x+=shift;const next=[x,y,x+w,y+h];clip=clip?[Math.max(clip[0],next[0]),Math.max(clip[1],next[1]),Math.min(clip[2],next[2]),Math.min(clip[3],next[3])]:next}
  const writable=(x,y)=>x>=0&&y>=0&&x<target.w&&y<target.h&&(!clip||(x>=clip[0]&&y>=clip[1]&&x<clip[2]&&y<clip[3]));
  const put=(x,y,v)=>{if(writable(x,y))target.pixels[y*target.w+x]=v};
  const u8=()=>{check(p<c.length,'truncated byte');return c[p++]};
  const u16=()=>{const v=word(c,p);p+=2;return v};
  const done=()=>check(p===c.length,'trailing call bytes');
  const blit=(im,x,y,opts)=>{check(!(opts&~63),'unsupported image options');for(let yy=0;yy<im.h;yy++)for(let xx=0;xx<im.w;xx++){let v=im.pixels[yy*im.w+xx];if(v===0&&(opts&16))continue;if(opts&32)v=15-v;put(x+xx+shift,y+yy,Math.floor(v*(opts&15)/15))}};
  if(op===9){const v=u8();done();check(v<=15,'invalid clear');for(let y=0;y<target.h;y++)for(let x=0;x<target.w;x++)put(x,y,v)}
  else if(op===1){const args=c.subarray(p),call=Uint8Array.from([1,0,...args]);const frame=new Uint8Array(5+call.length);frame.set([26,1,0,call.length&255,call.length>>8]);frame.set(call,5);const helper=new Screen(target.w,target.h);helper.apply(frame);const wide=args[0]===1,x=wide?word(args,1):args[1]*4,y=wide?word(args,3):args[2]*2,w=wide?word(args,5):args[3]*4,h=wide?word(args,7):args[4]*2;for(let yy=y;yy<y+h;yy++)for(let xx=x;xx<x+w;xx++)put(xx+shift,yy,helper.staged[yy*target.w+xx])}
  else if(op===4){const id=u16(),x=coord(),y=coord(),opts=u8();done();blit(image(this.complete(id,ctx.map)),x,y,opts)}
  else if(op===3){let x=signed(c,p);const y=signed(c,p+2);p+=4;const opts=u8(),n=u8();check(p+n===c.length,'stock text length');const chars=Array.from(new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(c.subarray(p)),s=>s.codePointAt(0));check(this.builtin,'stock glyph provider missing');for(let i=0;i<chars.length;i++){const cp=chars[i];if(cp>=1&&cp<=31){x+=cp-11;continue}let next=0;for(let j=i+1;j<chars.length;j++){if(chars[j]<1||chars[j]>31){next=chars[j];break}}const g=this.builtin(cp,next);check(g,'stock glyph missing');blit(g.image,x+g.x,y+g.y,opts);x+=g.advance}}
  else if(op===5){const id=u16();let x=coord();const y=coord(),opts=u8(),n=u8();check(p+n===c.length,'text length');const font=this.complete(id,ctx.map);check(font[0]===1&&font.length>=193,'not a font');for(let i=0;i<n;i++){const ch=u8();if(ch>=1&&ch<=31){x+=ch-11;continue}check(ch>=32&&ch<=127,'text outside font');const im=glyph(font,word(font,1+(ch-32)*2));blit(im,x,y,opts);x+=im.w}}
  else if(op===2){const id=u16(),x=coord(),y=coord(),w=u16(),h=u16(),dx=coord(),dy=coord();done();let src;if(id===SCREEN)src=ctx.screen;else if(id===CURRENT)src=target;else {const d=this.complete(id,ctx.map);check(!(d[0]&~4),'copy source not raw');src=image(d)}check(w>0&&h>0&&x>=0&&y>=0&&x+w<=src.w&&y+h<=src.h,'copy bounds');const snapshot=src.pixels.slice();for(let yy=0;yy<h;yy++)for(let xx=0;xx<w;xx++)put(dx+xx+shift,dy+yy,snapshot[(y+yy)*src.w+x+xx])}
  else if(op===6){const x=u16(),y=u16(),w=u16(),h=u16();check(w>0&&h>0&&x+w<=target.w&&y+h<=target.h&&c.length-p===16,'invalid LUT');for(let yy=y;yy<y+h;yy++)for(let xx=x;xx<x+w;xx++){const tx=xx+shift;if(!writable(tx,yy))continue;const v=target.pixels[yy*target.w+tx],entry=c[p+((tx+yy)&1)*8+(v>>1)];put(tx,yy,v&1?entry&15:entry>>4)}}
  else if(op===8){const x=coord(),y=coord(),w=u16(),h=u16(),radius=u16(),fill=u8(),border=u8(),outside=p<c.length?u8():16;done();check(w>0&&w<=640&&h>0&&h<=480&&fill<=15&&border<=16&&outside<=16,'invalid rounded rectangle');for(let yy=0;yy<h;yy++)for(let xx=0;xx<w;xx++){const tx=x+xx+shift,ty=y+yy;if(!writable(tx,ty))continue;if(!insideRound(xx,yy,w,h,radius)){if(outside<16)put(tx,ty,outside)}else if(border<16&&!insideRound(xx-1,yy-1,w-2,h-2,Math.max(0,radius-1)))put(tx,ty,border);else put(tx,ty,Math.max(fill,target.pixels[ty*target.w+tx]))}}
  else if(op===10){let x=coord(),y=coord();const ex=coord(),ey=coord(),color=u8();done();check(color<=15,'invalid line color');if([x,y,ex,ey].every(v=>Math.abs(v)<=4096)){const dx=Math.abs(ex-x),dy=-Math.abs(ey-y),sx=x<ex?1:-1,sy=y<ey?1:-1;let err=dx+dy;while(true){put(x+shift,y,color);if(x===ex&&y===ey)break;const twice=2*err;if(twice>=dy){err+=dy;x+=sx}if(twice<=dx){err+=dx;y+=sy}}}}
  else if(op===7){const id=u16();done();check(targetId===null,'list target override unsupported');this.list(id,target,ctx,shift,clip)}
  else throw Error('unsupported scene opcode '+op);
  if(targetId!==null){const data=pack(target);ctx.map.set(targetId,{data,next:data.length})}
 }
}
module.exports={SceneScreen,glyph,sequence};
