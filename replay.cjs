'use strict';
const {ResourceScreen}=require('./resources.cjs');
const LIMIT=16*1024*1024;
function decode(s){if(typeof s!=='string'||s.length%4||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s))throw Error('invalid base64');return Buffer.from(s,'base64')}
function replay(text){
 if(typeof text!=='string'||Buffer.byteLength(text)>LIMIT)throw Error('recording size limit');
 const rows=text.trim().split(/\r?\n/).map(l=>JSON.parse(l));const h=rows.shift();
 if(!h||h.type!=='header'||h.format!=='faceclaw-screen-recording'||h.version!==1||h.glasses!=='g2'||h.width!==640||h.height!==480)throw Error('unsupported recording profile');
 const screens={1:new ResourceScreen(),2:new ResourceScreen()},messages=new Map(),applied=new Set(),issues=[];let count=0;
 for(const e of rows){
  if(e.type==='state'){
   if(![1,2,3].includes(e.lenses)||e.width!==640||e.height!==480||e.root!==65535||(e.resources||[]).length)throw Error('unsupported baseline state (root/resources)');
   const raw=e.screen===undefined?Buffer.alloc(153600):decode(e.screen);if(raw.length!==153600)throw Error('baseline size');
   for(const side of [1,2])if(e.lenses&side){const s=screens[side];for(let i=0;i<raw.length;i++){s.staged[i*2]=raw[i]>>4;s.staged[i*2+1]=raw[i]&15}s.displayed=s.staged.slice()}
  }else if(e.type==='msg'&&e.sid===240){
   if(!Number.isSafeInteger(e.id)||![1,2,3].includes(e.lenses))throw Error('message identity');
   if(e.payload!==undefined){if(messages.has(e.id))throw Error('duplicate payload id');const body=decode(e.payload);if(body.length>65535)throw Error('payload size');messages.set(e.id,{mask:e.lenses,body,baseline:!!e.baseline})}
   else if(!messages.has(e.id)&&!e.baseline)throw Error('retry without original payload');
  }else if(e.type==='lens-ack'&&!e.nack){
   const m=messages.get(e.id);if(!m||m.baseline)continue;if(![1,2].includes(e.lens)||!(m.mask&e.lens))throw Error('ACK lens mismatch');
   const key=e.id+':'+e.lens;if(applied.has(key))continue;applied.add(key);
   try{screens[e.lens].apply(m.body);count++}catch(err){issues.push({id:e.id,lens:e.lens,error:err.message});return {complete:false,screens,count,issues}}
  }else if(e.type==='end'&&e.truncated){issues.push({error:'truncated recording'});return {complete:false,screens,count,issues}}
 }
 return {complete:issues.length===0,screens,count,issues};
}
module.exports={replay};
