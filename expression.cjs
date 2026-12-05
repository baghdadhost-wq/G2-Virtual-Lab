'use strict';
// Independently authored typed integer/float model of Faceclaw expression wire format.
const {literal}=require('./resources.cjs');
function need(x,m){if(!x)throw Error(m)}
function lengthAt(b,p){need(p<b.length,'expression length missing');const f=b[p++],n=f<128?1:f<192?2:f<224?3:f<240?4:f===240?5:0;need(n&&p+n-1<=b.length,'invalid expression length');let v=n===5?0:f&((1<<(8-n))-1);for(let i=1;i<n;i++)v=v*256+b[p++];return {v,p}}
function value(b,pos,frame){
 if(b[pos]!==255)return literal(b,pos);
 const l=lengthAt(b,pos+1),end=l.p+l.v;need(end<=b.length,'truncated expression');
 if(l.v>1024)return {value:0,pos:end};
 const s=[];let p=l.p,pending=false;
 const f=Math.fround;
 const push=(v,type='i')=>{need(s.length<32,'expression stack limit');v=type==='f'?f(v):v|0;need(Number.isFinite(v),'nonfinite value');s.push({v,type})};
 const take=()=>{need(s.length,'expression underflow');return s.pop()};
 const pop=(type='i')=>{const a=take();need(a.type===type,'expression type mismatch');return a.v};
 const toInt=x=>{need(Number.isFinite(x)&&x>=-2147483648&&x<2147483648,'integer overflow');return Math.trunc(x)};
 try{
  while(p<end){const op=b[p++];if(op===1){const x=literal(b.subarray(0,end),p);p=x.pos;push(x.value)}
   else if(op===2){need(p+4<=end,'float truncated');push(new DataView(b.buffer,b.byteOffset+p,4).getFloat32(0,true),'f');p+=4}
   else if(op===3){need(s.length,'expression underflow');const a=s.at(-1);push(a.v,a.type)}
   else if(op===4)take();
   else if(op===5){const y=take(),x=take();push(y.v,y.type);push(x.v,x.type)}
   else if(op===21)push(-pop());
   else if(op===50){const max=pop();need(max>=0,'negative time bound');const t=Math.min(frame.elapsedMs,max);pending||=t<max;push(t)}
   else if([16,17,18,19,20,22,23].includes(op)){const y=pop(),x=pop();let z;switch(op){case 16:z=x+y;break;case 17:z=x-y;break;case 18:z=Math.imul(x,y);break;case 19:need(y!==0,'division by zero');z=Math.trunc(x/y);break;case 20:need(y!==0,'division by zero');z=x%y;break;case 22:z=Math.min(x,y);break;case 23:z=Math.max(x,y)}push(z)}
   else if(op>=32&&op<=38){if(op===36)push(-pop('f'),'f');else{const y=pop('f'),x=pop('f');need(op!==35||y!==0,'float division by zero');push(({32:()=>x+y,33:()=>x-y,34:()=>x*y,35:()=>x/y,37:()=>Math.min(x,y),38:()=>Math.max(x,y)})[op](),'f')}}
   else if(op===48)push(pop(),'f');
   else if(op===49)push(toInt(pop('f')));
   else if(op===51){push((frame.fade??1024)/1024,'f');pending||=!!frame.fadeMoving}
   else if(op===64){const t=pop('f'),b1=pop('f'),a=pop('f');push(a+f(f(b1-a)*t),'f')}
   else if(op>=65&&op<=71){const t=Math.max(0,Math.min(1,pop('f'))),u=f(1-t);const curves=[()=>f(t*t)*f(3-f(2*t)),()=>t*t,()=>1-f(u*u),()=>t<.5?f(2*t)*t:1-f(f(2*u)*u),()=>f(t*t)*t,()=>1-f(f(u*u)*u),()=>t<.5?f(f(4*t)*t)*t:1-f(f(f(4*u)*u)*u)];push(curves[op-65](),'f')}
   else {const e=Error('unsupported expression opcode '+op);e.unsupported=true;throw e}
  }
  const last=take(),v=last.type==='f'?toInt(last.v):last.v;frame.animationPending||=pending;return {value:v,pos:end};
 }catch(e){if(e.unsupported)throw e;return {value:0,pos:end}}
}
module.exports={value};
