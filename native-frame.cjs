'use strict';
// Native framebuffer is unpacked gray4 (one pixel per byte), not the 640x480 protocol canvas.
const {SceneScreen}=require('./scene.cjs');
const {decode}=require('./scene-replay.cjs');
const W=576,H=288,MAX_JSON=300000;
const need=(x,m)=>{if(!x)throw Error(m)};
const word=n=>[n&255,n>>>8&255];
async function parseFrame(text,subtle){
 need(typeof text==='string'&&text.length<=MAX_JSON,'frame file limit');
 const d=JSON.parse(text);need(d&&d.schema==='g2-lab-frame/1'&&d.source==='blackwall-faceclaw38-main-reset'&&d.width===W&&d.height===H&&d.encoding==='u8-gray4','unsupported frame profile');
 need(d.scope?.full_boot_verified===false&&d.scope?.physical_device_verified===false&&d.scope?.lens_identity==='unassigned','invalid frame scope');
 need(/^[0-9a-f]{64}$/.test(d.sha256)&&subtle&&typeof subtle.digest==='function','SHA-256 unavailable');
 const p=decode(d.pixels,W*H);need(p.length===W*H,'invalid frame length');let n=0;for(const v of p){need(v<=15,'invalid pixel');if(v)n++}
 need(n>0&&n===d.nonzero,'frame count mismatch');
 const digest=Array.from(new Uint8Array(await subtle.digest('SHA-256',p)),v=>v.toString(16).padStart(2,'0')).join('');need(digest===d.sha256,'frame SHA-256 mismatch');
 const e=d.events;need(e?.irq_entries===1&&e.handler_calls===1&&e.event_completed===1&&e.event_chunks===4,'invalid event summary');
 return {width:W,height:H,pixels:p,events:{irq_entries:1,handler_calls:1,event_completed:1,event_chunks:4},source:d.source}
}
function commands(frame){
 need(frame.width===W&&frame.height===H&&frame.pixels instanceof Uint8Array&&frame.pixels.length===W*H,'invalid frame');
 const out=[]; // 16-row bands bound worst-case record size; no rescaling or optical assumptions.
 for(let y=0;y<H;y+=16){const h=Math.min(16,H-y),start=y*W,end=start+h*W,rle=[];for(let i=start;i<end;){const v=frame.pixels[i];need(v<=15,'invalid pixel');let n=1;while(i+n<end&&frame.pixels[i+n]===v&&n<65535)n++;
  if(n<=15)rle.push(n*16+v);else if(n<=255)rle.push(v,n);else rle.push(v,0,...word(n));i+=n}
  const call=[1,0,1,0,0,...word(y),...word(W),...word(h),...rle];out.push(Uint8Array.from([26,1,0,...word(call.length),...call]));
 }
 out.push(Uint8Array.of(28));return out
}
function renderFrame(frame){const screen=new SceneScreen(W,H);for(const c of commands(frame))screen.apply(c);return screen.displayed}
module.exports={parseFrame,commands,renderFrame,W,H,MAX_JSON};
