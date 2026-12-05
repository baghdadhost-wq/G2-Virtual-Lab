'use strict';
// Companion policy reference, independent from the existing virtual Session/AckWindow.
// Logical ACK bits are not the same thing as the ingress BLE arm. No radio I/O.
const CFW=240,DEFAULT_WINDOW=3,SMALL_WINDOW=8,SMALL_BYTES=512;
function deadline(sent,write,ack){
 if(![sent,write,ack].every(x=>Number.isSafeInteger(x)&&x>=0&&x<=Number.MAX_SAFE_INTEGER-3000))throw Error('invalid time');
 return Math.max(write+500,sent+3000,ack+3000);
}
function admitsSmall(inFlight,candidate){
 return candidate.sid===CFW&&candidate.size<=SMALL_BYTES&&inFlight.length<SMALL_WINDOW&&inFlight.every(x=>x.sid===CFW);
}
function newAttempt(required,stream,size,checksum){
 if(![1,2,3].includes(required)||!Number.isInteger(stream)||stream<0||stream>255||!Number.isInteger(size)||size<0||size>65535||!Number.isInteger(checksum)||checksum<0||checksum>65535)throw Error('invalid attempt');
 return {required,stream,size,checksum,mask:0,retry:false};
}
function applyAck(state,ack){
 const next={...state};let accepted=false;
 if(ack&&ack.stream===state.stream&&ack.message===0&&[1,2].includes(ack.lens)){
  if(ack.nack)next.retry=true;
  else if(ack.size===state.size&&ack.checksum===state.checksum){
   next.mask|=ack.lens;
   accepted=!next.retry&&(next.mask&next.required)===next.required;
  }
 }
 return {state:next,accepted,complete:(next.mask&next.required)===next.required};
}

// Ordered retirement and whole unresolved-window replay (not the BLE ingress or radio).
function windowOutcome(messages,now){
 const privateMessages=messages.filter(m=>m.sid===CFW);
 const complete=m=>(m.mask&m.required)===m.required;
 const head=privateMessages[0];
 const replay=privateMessages.some(m=>m.retry||(!complete(m)&&m.deadline>0&&m.deadline<=now));
 return {head:head&&!head.retry&&complete(head)?head.id:null,replay:replay?privateMessages.map(m=>m.id):[]};
}
module.exports={CFW,DEFAULT_WINDOW,SMALL_WINDOW,SMALL_BYTES,deadline,admitsSmall,newAttempt,applyAck,windowOutcome};
