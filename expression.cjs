'use strict';
// Independently authored integer subset of Faceclaw expression wire format.
const {literal}=require('./resources.cjs');
function need(x,m){if(!x)throw Error(m)}
function lengthAt(b,p){need(p<b.length,'expression length missing');const f=b[p++],n=f<128?1:f<192?2:f<224?3:f<240?4:f===240?5:0;need(n&&p+n-1<=b.length,'invalid expression length');let v=n===5?0:f&((1<<(8-n))-1);for(let i=1;i<n;i++)v=v*256+b[p++];return {v,p}}
function value(b,pos,frame){
 if(b[pos]!==255)return literal(b,pos);
 const l=lengthAt(b,pos+1),end=l.p+l.v;need(end<=b.length,'truncated expression');
 if(l.v>1024)return {value:0,pos:end};
 const s=[];let p=l.p,pending=false;
 const push=v=>{need(s.length<32,'expression stack limit');s.push(v|0)};
 const pop=()=>{need(s.length,'expression underflow');return s.pop()};
 try{
  while(p<end){const op=b[p++];if(op===1){const x=literal(b.subarray(0,end),p);p=x.pos;push(x.value)}
   else if(op===3){need(s.length,'expression underflow');push(s.at(-1))}
   else if(op===4)pop();
   else if(op===5){const y=pop(),x=pop();push(y);push(x)}
   else if(op===21)push(-pop());
   else if(op===50){const max=pop();need(max>=0,'negative time bound');const t=Math.min(frame.elapsedMs,max);pending||=t<max;push(t)}
   else if([16,17,18,19,20,22,23].includes(op)){const y=pop(),x=pop();let z;switch(op){case 16:z=x+y;break;case 17:z=x-y;break;case 18:z=Math.imul(x,y);break;case 19:need(y!==0,'division by zero');z=Math.trunc(x/y);break;case 20:need(y!==0,'division by zero');z=x%y;break;case 22:z=Math.min(x,y);break;case 23:z=Math.max(x,y)}push(z)}
   else {const e=Error('unsupported expression opcode '+op);e.unsupported=true;throw e}
  }
  const v=pop();frame.animationPending||=pending;return {value:v,pos:end};
 }catch(e){if(e.unsupported)throw e;return {value:0,pos:end}}
}
module.exports={value};
