'use strict';
// Strict static-scene replay; legacy replay.cjs remains unchanged.
// Browser-safe, no network or native Buffer dependency.
const {SceneScreen}=require('./scene.cjs');
const LIMIT=16*1024*1024,MAX_ROWS=100000,MAX_COMMANDS=10000;
const need=(x,m)=>{if(!x)throw Error(m)};
const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
function decode(s,max=153600){
 need(typeof s==='string'&&s.length<=4*Math.ceil(max/3)&&s.length%4===0&&/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s),'invalid base64');
 const n=s.length/4*3-(s.endsWith('==')?2:s.endsWith('=')?1:0);need(n<=max,'binary limit');
 const b=new Uint8Array(n);let p=0;for(let i=0;i<s.length;i+=4){const v=(alphabet.indexOf(s[i])<<18)|(alphabet.indexOf(s[i+1])<<12)|(Math.max(0,alphabet.indexOf(s[i+2]))<<6)|Math.max(0,alphabet.indexOf(s[i+3]));if(p<n)b[p++]=v>>16;if(p<n)b[p++]=v>>8;if(p<n)b[p++]=v}
 return b;
}
function unpack(b,w,h){need(b.length===Math.ceil(w/2)*h,'packed frame size');const p=new Uint8Array(w*h),stride=Math.ceil(w/2);for(let y=0;y<h;y++)for(let x=0;x<w;x++)p[y*w+x]=x&1?b[y*stride+(x>>1)]&15:b[y*stride+(x>>1)]>>4;return p}
function baseline(e,side,builtin,w,h){
 need(e.width===w&&e.height===h&&Number.isInteger(e.root)&&e.root>=0&&e.root<=65535,'invalid baseline');
 const s=new SceneScreen(w,h,undefined,side===2);s.builtin=builtin;
 const list=e.resources??[];need(Array.isArray(list)&&list.length<=4096,'baseline resources limit');
 for(const item of list){need(Number.isInteger(item.id)&&item.id>=0&&item.id<65534&&!s.resources.has(item.id),'invalid baseline resource ID');const data=decode(item.data,65536);need(data.length>0&&s.used()+data.length<=s.budget,'baseline cache budget');s.validateResource(data);s.resources.set(item.id,{data,next:data.length})}
 s.staged=e.screen===undefined?new Uint8Array(w*h):unpack(decode(e.screen),w,h);
 s.root=e.root;s.apply(Uint8Array.of(28));return s
}
function recordedFont(lines){
 const glyphs=new Map(),advances=new Map();let used=0;
 for(const line of lines){let e;try{e=JSON.parse(line)}catch{break}if(e.type!=='stock-font')continue;
  for(const g of e.glyphs??[]){need(Number.isInteger(g.cp)&&g.cp>=0&&g.cp<=0x10ffff&&Number.isInteger(g.width)&&g.width>=0&&g.width<=255&&Number.isInteger(g.height)&&g.height>=0&&g.height<=255&&Number.isInteger(g.x)&&Math.abs(g.x)<=4096&&Number.isInteger(g.y)&&Math.abs(g.y)<=4096,'invalid recorded glyph');
   const data=unpack(decode(g.pixels,32768),g.width,g.height);used+=data.length;need(used<=4*1024*1024&&glyphs.size<8192,'stock glyph budget');
   glyphs.set(g.cp,{image:{w:g.width,h:g.height,pixels:data},x:g.x,y:g.y})
  }
  for(const a of e.advances??[]){need(Array.isArray(a)&&a.length===3&&a.every(Number.isInteger)&&a[0]>=0&&a[0]<=0x10ffff&&a[1]>=0&&a[1]<=0x10ffff&&Math.abs(a[2])<=4096&&advances.size<65536,'invalid advance');advances.set(a[0]+':'+a[1],a[2])}
 }
 return (cp,next)=>{const g=glyphs.get(cp),advance=advances.get(cp+':'+next)??(next===0?0:undefined);need(g&&advance!==undefined,'missing recorded glyph or kerning: '+cp+'/'+next);return {...g,advance}}
}
function replayScene(text){
 need(typeof text==='string'&&text.length<=LIMIT&&new TextEncoder().encode(text).length<=LIMIT,'recording size limit');
 const lines=text.trim().split(/\r?\n/);need(lines.length<=MAX_ROWS,'row limit');
 const h=JSON.parse(lines.shift());need(h&&h.type==='header'&&h.format==='faceclaw-screen-recording'&&h.version===1&&h.glasses==='g2'&&Number.isInteger(h.width)&&h.width>=1&&h.width<=640&&Number.isInteger(h.height)&&h.height>=1&&h.height<=480,'unsupported recording profile');
 const screens={1:new SceneScreen(h.width,h.height),2:new SceneScreen(h.width,h.height,undefined,true)},messages=new Map(),issues=[],stats={applied:0,duplicates:0,nacks:0,wireBytes:0,frames:0,phoneComposites:0},seenState=new Set();
 const builtin=recordedFont(lines);for(const s of Object.values(screens))s.builtin=builtin;
 let ended=false,stopped=false;
 const result=()=>({complete:ended&&!stopped&&!issues.length,screens,stats,issues});
 for(let i=0;i<lines.length;i++){
  let e;
  try{
   need(!ended,'records after end');e=JSON.parse(lines[i]);need(e&&typeof e.type==='string','invalid event');
   if(e.type==='state'){
    need([1,2,3].includes(e.lenses),'invalid state mask');
    for(const side of [1,2])if(e.lenses&side)need(!seenState.has(side)&&!messages.size,'late or repeated baseline');
    const next={};for(const side of [1,2])if(e.lenses&side)next[side]=baseline(e,side,builtin,h.width,h.height);
    for(const side of [1,2])if(next[side]){screens[side]=next[side];seenState.add(side)}
   }else if(e.type==='msg'||e.type==='write'){
    if(e.wire!==undefined){need(Array.isArray(e.wire)&&e.wire.length<=65536,'invalid wire');for(const n of e.wire){need(Number.isSafeInteger(n)&&n>=0&&n<=65535,'invalid wire byte count');stats.wireBytes+=n}}
    if(e.type!=='msg')continue;
    need(Number.isSafeInteger(e.id)&&e.id>=0,'invalid message ID');
    if(e.sid!==240){if(!messages.has(e.id))messages.set(e.id,{stock:true});continue}
    need([1,2,3].includes(e.lenses),'invalid message mask');
    if(e.payload!==undefined){need(!messages.has(e.id)&&messages.size<MAX_COMMANDS,'duplicate payload or command limit');messages.set(e.id,{mask:e.lenses,body:decode(e.payload,65535),baseline:!!e.baseline,acked:0})}
    else {const m=messages.get(e.id);need(m&&!m.stock&&m.mask===e.lenses,'retry missing original or mask mismatch')}
   }else if(e.type==='lens-ack'){
    const m=messages.get(e.id);if(!m||m.stock)continue;
    need([1,2].includes(e.lens)&&(m.mask&e.lens),'ACK lens mismatch');
    if(e.nack){stats.nacks++;continue}
    if(m.baseline)continue;
    if(m.acked&e.lens){stats.duplicates++;continue}
    need(stats.applied<MAX_COMMANDS,'applied command limit');
    screens[e.lens].apply(m.body);m.acked|=e.lens;stats.applied++;
    if(m.body[0]===28)stats.frames++;
   }else if(e.type==='screen'&&e.source==='phone')stats.phoneComposites++;
   else if(e.type==='end'){ended=true;if(e.truncated)issues.push({error:'truncated recording'})}
  }catch(err){issues.push({line:i+2,id:e?.id,lens:e?.lens,error:err.message});stopped=true;break}
 }
 if(!ended&&!stopped)issues.push({error:'missing recording end'});
 // A missing acknowledgement is not evidence that a lens applied a message.
 for(const [id,m] of messages)if(!m.stock&&!m.baseline&&m.acked!==m.mask&&issues.length<100)issues.push({id,error:'unconfirmed lens delivery',missing:m.mask&~m.acked});
 return result()
}
module.exports={replayScene,decode,unpack};
